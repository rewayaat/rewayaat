package com.rewayaat.controllers.rest;

import com.rewayaat.config.ESClientProvider;
import com.rewayaat.core.HadithObjectCollection;
import com.rewayaat.core.HadithSourceFilter;
import com.rewayaat.core.QueryMode;
import com.rewayaat.core.QueryStringQueryResult;
import com.rewayaat.core.UpdateRequest;
import com.rewayaat.core.data.HadithObject;
import com.rewayaat.core.data.UserAccount;
import com.rewayaat.service.ClosestWording;
import com.rewayaat.service.AuthService;
import com.rewayaat.service.HadithEditorAccessService;
import com.rewayaat.service.HadithQueryService;
import com.rewayaat.service.QuranicInsightsService;
import com.rewayaat.service.PageLocale;
import com.rewayaat.service.SearchFacets;
import com.rewayaat.service.SearchLog;
import com.rewayaat.service.SimilarHadithService;
import io.swagger.v3.oas.annotations.Hidden;
import jakarta.servlet.http.HttpServletRequest;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.responses.ApiResponse;
import io.swagger.v3.oas.annotations.responses.ApiResponses;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.CookieValue;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseBody;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import co.elastic.clients.elasticsearch._types.SortOptions;
import co.elastic.clients.elasticsearch._types.SearchType;
import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.elasticsearch.core.SearchRequest;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

/**
 * API for working with narrations.
 */
@Service
@org.springframework.stereotype.Controller
@RequestMapping("/v1/narrations")
public class HadithController {

    private static final Logger LOGGER = LoggerFactory.getLogger(HadithController.class);
    private static final com.fasterxml.jackson.databind.ObjectMapper JSON = new com.fasterxml.jackson.databind.ObjectMapper();
    private static final Set<String> NON_PERSISTED_FIELDS = Set.of(
            "_id",
            "id",
            "englishContent",
            "englishChain",
            "arabicContent",
            "arabicChain",
            "_resultOrdinal",
            "expanded",
            "detailsOpen",
            "relatedOpen",
            "similarOpen",
            "similarCount",
            "similarCountLoading",
            "similarItemsLoading",
            "similarItemsLoaded",
            "similarItems",
            "similarActiveIndex",
            "similarError",
            "similarHighlightKey",
            "similarHighlightTone",
            "_similarPrefetched",
            "quranicInsightsCount",
            "quranicInsightsCountLoading",
            "quranicInsightsItemsLoading",
            "quranicInsightsItemsLoaded",
            "quranicInsightsItems",
            "quranicInsightsOpen",
            "quranicInsightsActiveIndex",
            "quranicInsightsError",
            "_quranicInsightsPrefetched",
            "sidecarActiveTab");
    private static final List<String> TEXT_FIELDS = List.of(
            "source",
            "book",
            "number",
            "part",
            "edition",
            "chapter",
            "publisher",
            "section",
            "volume",
            "notes",
            "arabic",
            "english");

    @Autowired
    private HadithQueryService hadithQueryService;
    @Autowired
    private SearchLog searchLog;
    @Autowired
    private ClosestWording closestWording;
    @Autowired
    private SearchFacets searchFacets;
    @Autowired
    private SimilarHadithService similarHadithService;
    @Autowired
    private QuranicInsightsService quranicInsightsService;
    @Autowired
    private AuthService authService;
    @Autowired
    private HadithEditorAccessService hadithEditorAccessService;

    @CrossOrigin(origins = { "*" }, allowCredentials = "false")
    @Operation(summary = "Returns a list of narrations matching the given query.")
    @ApiResponses(value = {
            @ApiResponse(responseCode = "200", description = "Returns a list of narrations matching the given query."),
            @ApiResponse(responseCode = "404", description = "Bad request"),
            @ApiResponse(responseCode = "500", description = "Internal server error")
    })
    // @Cacheable(value = "queries")
    @RequestMapping(method = RequestMethod.GET, produces = "application/json")
    @ResponseBody
    public HadithObjectCollection queryHadith(
            @Parameter(name = "q", description = "The query to execute.") @RequestParam(value = "q", defaultValue = "") String query,
            @Parameter(name = "sort_fields", description = "Sort fields for lookup queries.", required = false) @RequestParam(value = "sort_fields", defaultValue = "", required = false) String sortFields,
            @Parameter(name = "match_mode", description = "Search strictness: flexible (default) or precise.", required = false) @RequestParam(value = "match_mode", defaultValue = "flexible", required = false) String matchMode,
            @Parameter(name = "page", description = "The number of the page to return.", required = false) @RequestParam(value = "page", defaultValue = "1") int page,
            @Parameter(name = "per_page", description = "Number of hadith to include per page.") @RequestParam(value = "per_page", defaultValue = "20") int perPage,
            @Parameter(name = "topic_tags", description = "Controlled topic tags that all must match.", required = false) @RequestParam(value = "topic_tags", required = false) List<String> topicTags,
            @Parameter(name = "topic_tags_any", description = "Controlled topic tags where any may match.", required = false) @RequestParam(value = "topic_tags_any", required = false) List<String> topicTagsAny,
            @Parameter(name = "book", description = "Book slug (as in /books/<slug>). Repeatable, at most 5; any one of them may hold the narration.", required = false) @RequestParam(value = "book", required = false) List<String> books,
            @Parameter(name = "narrator", description = "Narrator id (n followed by six digits). Repeatable, at most 3; every one of them must be in the isnad.", required = false) @RequestParam(value = "narrator", required = false) List<String> narrators,
            @Parameter(name = "verse", description = "Qur'an verse, surah:ayah as in 2:255. Repeatable, at most 3; the narration must be linked to every one of them.", required = false) @RequestParam(value = "verse", required = false) List<String> verses,
            HttpServletRequest request)
            throws Exception {
        if (perPage < 1) {
            perPage = 20;
        }
        LOGGER.debug("Hadith query: q='{}', page={}, per_page={}, sort_fields='{}', topic_tags={}, topic_tags_any={}",
                query, page, perPage, sortFields, topicTags, topicTagsAny);
        SearchFacets.Narrators pinnedNarrators = searchFacets.resolveNarrators(narrators);
        SearchFacets.Books pinnedBooks = searchFacets.resolveBooks(books);
        SearchFacets.Verses pinnedVerses = searchFacets.resolveVerses(verses);
        // No words and nothing to filter by - every pin was invalid, or the kill switch
        // dropped them - would otherwise sort the whole corpus by script for nobody: the
        // page shows the welcome content in that case, so this is only ever a bot's request.
        // Answered without touching Elasticsearch.
        if (query.isBlank() && sortFields.isEmpty() && !anyValue(topicTags) && !anyValue(topicTagsAny)
                && pinnedNarrators.ids().isEmpty() && pinnedBooks.names().isEmpty()
                && pinnedVerses.keys().isEmpty()) {
            HadithObjectCollection nothing = new HadithObjectCollection(new java.util.LinkedList<>(), 0, 0);
            if (searchFacets.enabled()) {
                nothing.setBookFacets(List.of());
                nothing.setNarratorFacets(List.of());
                nothing.setVerseFacets(List.of());
            }
            Map<String, Object> applied = new LinkedHashMap<>();
            applied.put("books", List.of());
            applied.put("narrators", List.of());
            applied.put("verses", List.of());
            applied.put("droppedNarrators", pinnedNarrators.dropped());
            nothing.setAppliedFilters(applied);
            return nothing;
        }
        // With no words every score is equal, so a narrator's narrations would come back in
        // index order. Book order is how the narrator page lists them. The mode stays SEARCH:
        // this is a sort, not a lookup. An explicit sort_fields always wins.
        String effectiveSort = sortFields;
        if (query.isBlank() && sortFields.isEmpty()) {
            effectiveSort = "book:asc,volume:asc,number:asc";
        }
        List<SortOptions> sortBuilders = hadithQueryService.setupSortBuilders(effectiveSort);
        QueryMode queryMode = QueryMode.SEARCH;
        if (!sortFields.isEmpty()) {
            // Assumption: If sort values are provided, a lookup query is required.
            queryMode = QueryMode.LOOKUP;
        }
        boolean strictMatchMode = hadithQueryService.isPreciseMatchMode(matchMode);
        HadithObjectCollection results;
        try {
            results = new QueryStringQueryResult(
                    hadithQueryService.enhanceQuery(query, queryMode, strictMatchMode),
                    page - 1,
                    perPage,
                    sortBuilders,
                    strictMatchMode,
                    0,
                    topicTags,
                    topicTagsAny)
                    // so an isnād link on the Arabic site stays on the Arabic site
                    .withLinkPrefix(request == null ? "" : PageLocale.of(request).prefix())
                    .withPhrase(queryMode == QueryMode.SEARCH ? hadithQueryService.phraseOf(query) : null)
                    .withNarrators(pinnedNarrators.ids())
                    .withBooks(pinnedBooks.names())
                    .withVerses(pinnedVerses.keys())
                    .withFacetCounts(searchFacets.enabled())
                    .result();
        } catch (Exception e) {
            // Otherwise a kind of search that always fails is one nobody ever hears about.
            if (queryMode == QueryMode.SEARCH && request != null) {
                searchLog.recordFailure(query, page, PageLocale.of(request).isArabic() ? "ar" : "en",
                        request.getServerName(), request.getHeader("User-Agent"));
            }
            throw e;
        }
        // Under a filter, nothing found may only mean that the filter left it out.
        if (results.getTotalResultSetSize() == 0 && queryMode == QueryMode.SEARCH && page <= 1
                && !anyValue(topicTags) && !anyValue(topicTagsAny) && pinnedNarrators.ids().isEmpty()
                && pinnedBooks.names().isEmpty() && pinnedVerses.keys().isEmpty()) {
            results.setClosestWording(closestWording.find(query));
        }
        // Labels for the counts, first page only: an append page ran no aggregation and the
        // reader's screen already holds the facets. The kill switch leaves the keys out.
        if (searchFacets.enabled()) {
            if (page <= 1) {
                results.setBookFacets(searchFacets.bookFacets(results.getBookCounts()));
                results.setNarratorFacets(searchFacets.narratorFacets(results.getNarratorCounts()));
                results.setVerseFacets(searchFacets.verseFacets(results.getVerseCounts()));
            }
        }
        Map<String, Object> applied = new LinkedHashMap<>();
        applied.put("books", pinnedBooks.labels());
        applied.put("narrators", pinnedNarrators.labels());
        applied.put("verses", pinnedVerses.labels());
        applied.put("droppedNarrators", pinnedNarrators.dropped());
        results.setAppliedFilters(applied);
        // Recorded after the answer exists, so the result count is part of the row and a
        // search that found nothing is as visible as a popular one. Never before: a reader
        // waits on the search, not on us keeping notes about it.
        // Never for blank words: browsing by a filter alone would add empty-query rows and
        // inflate the search counts.
        if (queryMode == QueryMode.SEARCH && request != null && !query.isBlank()) {
            searchLog.record(query, results.getTotalResultSetSize(), page,
                    PageLocale.of(request).isArabic() ? "ar" : "en",
                    request.getServerName(), request.getHeader("User-Agent"));
        }
        return results;
    }

    private static boolean anyValue(List<String> values) {
        return values != null && values.stream().anyMatch(v -> v != null && !v.isBlank());
    }

    @CrossOrigin(origins = { "*" }, allowCredentials = "false")
    @Operation(summary = "Fetches one narration by id.")
    @ApiResponses(value = {
            @ApiResponse(responseCode = "200", description = "Narration returned."),
            @ApiResponse(responseCode = "404", description = "Narration not found")
    })
    @RequestMapping(value = "/{id}", method = RequestMethod.GET, produces = "application/json")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> hadithById(
            @Parameter(name = "id", description = "The narration id.", required = true)
            @PathVariable("id") String id) throws Exception {
        HadithObject narration = loadNarration(id);
        if (narration == null) {
            return notFound("Narration not found.");
        }
        Map<String, Object> payload = new HashMap<>();
        payload.put("ok", true);
        payload.put("narration", narration);
        return new ResponseEntity<>(payload, HttpStatus.OK);
    }

    @Hidden
    @CrossOrigin(origins = { "*" }, allowCredentials = "false")
    @RequestMapping(value = "/{id}", method = RequestMethod.PUT, produces = "application/json")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> updateHadith(
            @CookieValue(value = AuthService.AUTH_COOKIE, required = false) String sessionToken,
            @Parameter(name = "id", description = "The narration id.", required = true)
            @PathVariable("id") String id,
            @RequestBody(required = false) Map<String, Object> payload) throws Exception {
        UserAccount user = authService.authenticatedUser(sessionToken);
        if (user == null) {
            return unauthorized("Authentication required.");
        }
        if (hadithEditorAccessService == null || !hadithEditorAccessService.canEdit(user.getEmail())) {
            return forbidden("Your account is not allowed to edit narrations.");
        }
        String narrationId = id == null ? "" : id.trim();
        if (narrationId.isEmpty()) {
            return badRequest("Narration id is required.");
        }
        // The edit path re-indexes the whole document, so it must keep internal fields
        // (semantic_vector) that are stripped from every response.
        HadithObject existing = loadNarration(narrationId, true);
        if (existing == null) {
            return notFound("Narration not found.");
        }
        if (payload == null || payload.isEmpty()) {
            return badRequest("Narration payload is required.");
        }
        Map<String, Object> merged = new LinkedHashMap<>(JSON.convertValue(existing, Map.class));
        merged.putAll(sanitizeEditablePayload(payload));
        NON_PERSISTED_FIELDS.forEach(merged::remove);
        HadithObject updated = JSON.convertValue(merged, HadithObject.class);
        new UpdateRequest(updated, narrationId).execute();

        Map<String, Object> response = new HashMap<>();
        response.put("ok", true);
        response.put("narration", loadNarration(narrationId));
        return new ResponseEntity<>(response, HttpStatus.OK);
    }

    @CrossOrigin(origins = { "*" }, allowCredentials = "false")
    @Operation(summary = "Returns narrations similar to a given narration id.")
    @ApiResponses(value = {
            @ApiResponse(responseCode = "200", description = "Returns similar narrations."),
            @ApiResponse(responseCode = "400", description = "Bad request"),
            @ApiResponse(responseCode = "500", description = "Internal server error")
    })
    @RequestMapping(value = "/similar", method = RequestMethod.GET, produces = "application/json")
    @ResponseBody
    public HadithObjectCollection similarHadith(
            @Parameter(name = "id", description = "The source narration id.", required = true)
            @RequestParam(value = "id") String id,
            @Parameter(name = "page", description = "The page to return.")
            @RequestParam(value = "page", defaultValue = "1", required = false) int page,
            @Parameter(name = "per_page", description = "Number of similar hadith to include per page.")
            @RequestParam(value = "per_page", defaultValue = "8", required = false) int perPage,
            @Parameter(name = "all", description = "If true, returns the full similar-hadith collection.", required = false)
            @RequestParam(value = "all", defaultValue = "false", required = false) boolean all,
            @Parameter(name = "lang", description = "The site language the caller is reading, so the narrator links in each chain stay inside it.", required = false)
            @RequestParam(value = "lang", defaultValue = "", required = false) String lang) throws Exception {
        if (page < 1) {
            page = 1;
        }
        // The panel is filled by an XHR to a path with no /ar prefix on it, so the language
        // has to be asked for. Anything else means English, which is the site's default.
        String linkPrefix = "ar".equals(lang) ? "/ar" : "";
        if (all) {
            return similarHadithService.findSimilar(id, 0, Integer.MAX_VALUE, linkPrefix);
        }
        if (perPage > 25) {
            perPage = 25;
        }
        if (perPage < 0) {
            perPage = 0;
        }
        return similarHadithService.findSimilar(id, page - 1, perPage, linkPrefix);
    }

    @CrossOrigin(origins = { "*" }, allowCredentials = "false")
    @Operation(summary = "Returns Quranic insight verse candidates for a given narration id.")
    @ApiResponses(value = {
            @ApiResponse(responseCode = "200", description = "Returns Quranic insight candidates."),
            @ApiResponse(responseCode = "400", description = "Bad request"),
            @ApiResponse(responseCode = "500", description = "Internal server error")
    })
    @RequestMapping(value = "/quranic_insights", method = RequestMethod.GET, produces = "application/json")
    @ResponseBody
    public Map<String, Object> quranicInsights(
            @Parameter(name = "id", description = "The source narration id.", required = true)
            @RequestParam(value = "id") String id,
            @Parameter(name = "count_only", description = "If true, returns only the candidate count.", required = false)
            @RequestParam(value = "count_only", defaultValue = "false", required = false) boolean countOnly,
            @Parameter(name = "all", description = "If true, returns the full Quranic insight candidate list.", required = false)
            @RequestParam(value = "all", defaultValue = "false", required = false) boolean all) {
        return quranicInsightsService.insightOverview(id, countOnly, all);
    }

    @CrossOrigin(origins = { "*" }, allowCredentials = "false")
    @Operation(summary = "Where the text of each narration quotes, cites or names the Qur'an, with the verses and surahs it points at.")
    @ApiResponses(value = {
            @ApiResponse(responseCode = "200", description = "Returns quote places per narration id."),
            @ApiResponse(responseCode = "500", description = "Internal server error")
    })
    @RequestMapping(value = "/verse_quotes", method = RequestMethod.GET, produces = "application/json")
    @ResponseBody
    public Map<String, Object> verseQuotes(
            @Parameter(name = "ids", description = "Comma-separated narration ids, at most 100.", required = true)
            @RequestParam(value = "ids") String ids) {
        return quranicInsightsService.verseQuotes(java.util.Arrays.asList(ids.split(",")));
    }

    @CrossOrigin(origins = { "*" }, allowCredentials = "false")
    @Operation(summary = "Finds which result page contains a target narration id for a given query and sort.")
    @ApiResponses(value = {
            @ApiResponse(responseCode = "200", description = "Returns page information for the target narration."),
            @ApiResponse(responseCode = "400", description = "Bad request"),
            @ApiResponse(responseCode = "500", description = "Internal server error")
    })
    @RequestMapping(value = "/page_for_id", method = RequestMethod.GET, produces = "application/json")
    @ResponseBody
    public Map<String, Object> pageForHadithId(
            @Parameter(name = "id", description = "The target narration id.", required = true)
            @RequestParam(value = "id") String id,
            @Parameter(name = "q", description = "The query scope used for navigation.", required = true)
            @RequestParam(value = "q") String query,
            @Parameter(name = "sort_fields", description = "Sort fields for lookup queries.", required = false)
            @RequestParam(value = "sort_fields", defaultValue = "", required = false) String sortFields,
            @Parameter(name = "match_mode", description = "Search strictness: flexible (default) or precise.", required = false)
            @RequestParam(value = "match_mode", defaultValue = "flexible", required = false) String matchMode,
            @Parameter(name = "per_page", description = "Number of hadith per page.")
            @RequestParam(value = "per_page", defaultValue = "20", required = false) int perPage) throws Exception {
        if (perPage < 1) {
            perPage = 20;
        }
        Map<String, Object> payload = new HashMap<>();
        int maxScanned = 10000;
        payload.put("ok", true);
        payload.put("page", 1);
        payload.put("per_page", perPage);
        payload.put("found", false);
        payload.put("maxScanned", maxScanned);

        String targetId = id == null ? "" : id.trim();
        String safeQuery = query == null ? "" : query.trim();
        if (targetId.isEmpty() || safeQuery.isEmpty()) {
            return payload;
        }

        List<SortOptions> sortBuilders = hadithQueryService.setupSortBuilders(sortFields);
        QueryMode queryMode = sortFields == null || sortFields.isEmpty() ? QueryMode.SEARCH : QueryMode.LOOKUP;
        boolean strictMatchMode = hadithQueryService.isPreciseMatchMode(matchMode);
        String enhancedQuery = hadithQueryService.enhanceQuery(safeQuery, queryMode, strictMatchMode);
        // Ranked as the search ranks, or the page found here is not the page the reader sees.
        String phrase = queryMode == QueryMode.SEARCH ? hadithQueryService.phraseOf(safeQuery) : null;

        SearchRequest.Builder searchBuilder = new SearchRequest.Builder()
                .index(ESClientProvider.INDEX)
                .searchType(SearchType.DfsQueryThenFetch)
                .query(q -> q.bool(b -> {
                    b.should(s -> s.queryString(qs -> qs.query(enhancedQuery)));
                    QueryStringQueryResult.applyPhraseBoost(b, phrase);
                    return b;
                }))
                .size(maxScanned)
                .source(sc -> sc.fetch(false));
        for (SortOptions sortOption : sortBuilders) {
            searchBuilder.sort(sortOption);
        }

        try (ESClientProvider provider = new ESClientProvider()) {
            SearchResponse<Map> response = provider.client().search(searchBuilder.build(), Map.class);
            List<Hit<Map>> hits = response.hits().hits();
            for (int i = 0; i < hits.size(); i++) {
                if (targetId.equals(hits.get(i).id())) {
                    payload.put("found", true);
                    payload.put("page", (i / perPage) + 1);
                    break;
                }
            }
        }
        return payload;
    }

    private HadithObject loadNarration(String id) throws Exception {
        return loadNarration(id, false);
    }

    /**
     * Loads a narration by id.
     *
     * @param includeInternalFields when {@code true} the full {@code _source} is fetched,
     *        including the {@code semantic_vector} dense vector. Only the edit path needs
     *        this: it re-indexes the whole document, so dropping the vector would delete it
     *        from Elasticsearch. Every response path must leave this {@code false} — see
     *        {@link com.rewayaat.core.HadithSourceFilter}.
     */
    private HadithObject loadNarration(String id, boolean includeInternalFields) throws Exception {
        String narrationId = id == null ? "" : id.trim();
        if (narrationId.isEmpty()) {
            return null;
        }
        try (ESClientProvider provider = new ESClientProvider()) {
            GetResponse<Map> response = provider.client().get(g -> {
                g.index(ESClientProvider.INDEX).id(narrationId);
                if (!includeInternalFields) {
                    g.sourceExcludes(HadithSourceFilter.excludes());
                }
                return g;
            }, Map.class);
            if (!response.found() || response.source() == null) {
                return null;
            }
            Map<String, Object> map = new LinkedHashMap<>(response.source());
            map.put("_id", narrationId);
            return JSON.convertValue(map, HadithObject.class);
        }
    }

    private Map<String, Object> sanitizeEditablePayload(Map<String, Object> payload) {
        Map<String, Object> sanitized = new LinkedHashMap<>();
        if (payload == null || payload.isEmpty()) {
            return sanitized;
        }
        for (Map.Entry<String, Object> entry : payload.entrySet()) {
            String key = entry.getKey();
            if (key == null || NON_PERSISTED_FIELDS.contains(key)) {
                continue;
            }
            sanitized.put(key, entry.getValue());
        }
        for (String field : TEXT_FIELDS) {
            if (sanitized.containsKey(field)) {
                sanitized.put(field, normalizeTextValue(sanitized.get(field)));
            }
        }
        if (sanitized.containsKey("topic_tags")) {
            sanitized.put("topic_tags", sanitizeStringList(sanitized.get("topic_tags")));
        }
        if (sanitized.containsKey("history")) {
            sanitized.put("history", sanitizeStringList(sanitized.get("history")));
        }
        if (sanitized.containsKey("tags")) {
            sanitized.put("tags", sanitizeFlexibleTagList(sanitized.get("tags")));
        }
        if (sanitized.containsKey("gradings")) {
            sanitized.put("gradings", sanitizeObjectList(sanitized.get("gradings")));
        }
        // Never sent to the editor (HadithSourceFilter), so whatever comes back is not an edit:
        // the stored value stays.
        sanitized.remove("related");
        return sanitized;
    }

    private String normalizeTextValue(Object raw) {
        if (raw == null) {
            return null;
        }
        String value = String.valueOf(raw).trim();
        return value.isEmpty() ? null : value;
    }

    private List<String> sanitizeStringList(Object raw) {
        if (!(raw instanceof List<?> items)) {
            return Collections.emptyList();
        }
        LinkedHashSet<String> values = new LinkedHashSet<>();
        for (Object item : items) {
            if (item == null) {
                continue;
            }
            String value = String.valueOf(item).trim();
            if (!value.isEmpty()) {
                values.add(value);
            }
        }
        return new ArrayList<>(values);
    }

    private List<Object> sanitizeFlexibleTagList(Object raw) {
        if (!(raw instanceof List<?> items)) {
            return Collections.emptyList();
        }
        List<Object> values = new ArrayList<>();
        for (Object item : items) {
            if (item == null) {
                continue;
            }
            if (item instanceof Map<?, ?> mapValue) {
                if (!mapValue.isEmpty()) {
                    values.add(new LinkedHashMap<>(mapValue));
                }
                continue;
            }
            String value = String.valueOf(item).trim();
            if (!value.isEmpty()) {
                values.add(value);
            }
        }
        return values;
    }

    private List<Map<String, Object>> sanitizeObjectList(Object raw) {
        if (!(raw instanceof List<?> items)) {
            return Collections.emptyList();
        }
        List<Map<String, Object>> values = new ArrayList<>();
        for (Object item : items) {
            if (!(item instanceof Map<?, ?> rawMap) || rawMap.isEmpty()) {
                continue;
            }
            Map<String, Object> value = new LinkedHashMap<>();
            rawMap.forEach((key, entryValue) -> {
                if (key == null) {
                    return;
                }
                if (entryValue instanceof String strValue) {
                    String trimmed = strValue.trim();
                    if (!trimmed.isEmpty()) {
                        value.put(String.valueOf(key), trimmed);
                    }
                    return;
                }
                if (entryValue != null) {
                    value.put(String.valueOf(key), entryValue);
                }
            });
            if (!value.isEmpty()) {
                values.add(value);
            }
        }
        return values;
    }

    private ResponseEntity<Map<String, Object>> badRequest(String message) {
        return response(HttpStatus.BAD_REQUEST, message);
    }

    private ResponseEntity<Map<String, Object>> unauthorized(String message) {
        return response(HttpStatus.UNAUTHORIZED, message);
    }

    private ResponseEntity<Map<String, Object>> forbidden(String message) {
        return response(HttpStatus.FORBIDDEN, message);
    }

    private ResponseEntity<Map<String, Object>> notFound(String message) {
        return response(HttpStatus.NOT_FOUND, message);
    }

    private ResponseEntity<Map<String, Object>> response(HttpStatus status, String message) {
        Map<String, Object> payload = new HashMap<>();
        payload.put("ok", false);
        payload.put("message", Objects.toString(message, ""));
        return new ResponseEntity<>(payload, status);
    }
}
