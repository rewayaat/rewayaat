package com.rewayaat.controllers.rest;

import com.rewayaat.mcp.NarrationRepository;
import com.rewayaat.service.ArabicNames;
import com.rewayaat.service.NarratorFinder;
import com.rewayaat.service.NarratorService;
import com.rewayaat.service.UiMessages;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.responses.ApiResponse;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseBody;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * The narrator API. The page itself is {@link com.rewayaat.controllers.NarratorPageController}.
 *
 * What it returns is not a judgment of ours: it is what each Rijal book says of the man, under
 * that book's name and page. The narrations endpoint the June code carried is not restored — it
 * needs every chain resolved to a person, a later stage.
 */
@Controller
public class NarratorController {

    private static final int MAX_BRIEFS = 40;

    @Autowired
    private NarratorFinder finder;

    @Autowired
    private NarratorService narratorService;

    // Even an error a reader only meets as JSON is a string a reader meets, so it comes
    // from the catalogue like every other one.
    @Autowired
    private UiMessages messages;

    @Autowired
    private com.rewayaat.service.ProminentNarrators prominent;

    @Autowired
    private NarrationRepository narrations;

    /** The lists a teacher or a pupil can stand in, which carry the narrations they share. */
    private static final List<String> RELATION_FIELDS = List.of(
            "narrated_from", "narrated_to", "chain_from", "chain_to");
    private static final int PAIR_PAGE = 25;
    private static final int SNIPPET = 240;

    /** Longer than any name the index holds; past it the words are not a name. */
    private static final int LONGEST_NAME = 120;

    /**
     * Whether a man, by any of his names, narrated to or from this one. Asked by the box on
     * the Teachers &amp; students tab; like the pair below, it is never linked.
     */
    @CrossOrigin(origins = {"*"}, allowCredentials = "false")
    @RequestMapping(value = "/v1/narrators/{id}/find", method = RequestMethod.GET,
                    produces = "application/json")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> find(
            @Parameter(name = "id", description = "The narrator whose page it is, «n000394»",
                       required = true)
            @PathVariable("id") String id,
            @Parameter(name = "q", description = "A name, in Arabic or transliterated")
            @RequestParam(value = "q", defaultValue = "") String query) {
        Map<String, Object> payload = new LinkedHashMap<>();
        String text = query.trim();
        if (text.length() < 2 || text.length() > LONGEST_NAME) {
            payload.put("ok", false);
            return new ResponseEntity<>(payload, HttpStatus.BAD_REQUEST);
        }
        Map<String, Object> found = finder.find(id, text);
        payload.put("ok", found != null);
        if (found == null) {
            return new ResponseEntity<>(payload, HttpStatus.NOT_FOUND);
        }
        payload.putAll(found);
        return new ResponseEntity<>(payload, HttpStatus.OK);
    }

    /**
     * The narrations in which one man stands right beside another in the chain.
     *
     * <p>A row under «Narrates from» says «in 61 narrations here»; this lists them. The ids
     * are the ones the index build recorded for the pair while it counted the steps, so the
     * list is exactly what the count counted and no search is run to find it. It is fetched
     * by the page when a reader opens the row, not linked: a URL per pair would be a million
     * pages for a crawler to walk, and /v1/ is disallowed to them.
     */
    @CrossOrigin(origins = {"*"}, allowCredentials = "false")
    @RequestMapping(value = "/v1/narrators/{id}/with/{other}", method = RequestMethod.GET,
                    produces = "application/json")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> shared(
            @Parameter(name = "id", description = "The narrator whose page it is, «n000394»",
                       required = true)
            @PathVariable("id") String id,
            @Parameter(name = "other", description = "The man beside him, «n000399»",
                       required = true)
            @PathVariable("other") String other,
            @RequestParam(value = "page", defaultValue = "1") int page) {
        Map<String, Object> payload = new LinkedHashMap<>();
        Map<String, Object> narrator = narratorService.getNarrator(id);
        if (narrator == null) {
            payload.put("ok", false);
            return new ResponseEntity<>(payload, HttpStatus.NOT_FOUND);
        }
        Set<String> ids = new LinkedHashSet<>();
        for (String field : RELATION_FIELDS) {
            if (!(narrator.get(field) instanceof List<?> rows)) {
                continue;
            }
            for (Object row : rows) {
                if (row instanceof Map<?, ?> map && other.equals(map.get("person_id"))
                        && map.get("narration_ids") instanceof List<?> held) {
                    held.forEach(h -> ids.add(String.valueOf(h)));
                }
            }
        }
        // Both men's rows, not only the first's. A pair is stored on the page of the man who
        // lists the other, so asking from the other side found nothing: Muḥammad b. ʿAbd
        // al-Jabbār's page showed his chief student Aḥmad b. Idrīs with no narrations, while
        // the same pair asked from Aḥmad's side gave 510.
        Map<String, Object> partner = narratorService.getNarrator(other);
        if (partner != null) {
            for (String field : RELATION_FIELDS) {
                if (!(partner.get(field) instanceof List<?> rows)) {
                    continue;
                }
                for (Object row : rows) {
                    if (row instanceof Map<?, ?> map && id.equals(map.get("person_id"))
                            && map.get("narration_ids") instanceof List<?> held) {
                        held.forEach(h -> ids.add(String.valueOf(h)));
                    }
                }
            }
        }
        ids.addAll(familyChains.between(id, other));
        List<String> all = new ArrayList<>(ids);
        int from = Math.min(Math.max(page - 1, 0) * PAIR_PAGE, all.size());
        List<String> slice = all.subList(from, Math.min(from + PAIR_PAGE, all.size()));
        List<Map<String, Object>> out = new ArrayList<>();
        try {
            for (NarrationRepository.Narration n : narrations.getAll(slice, true)) {
                Map<String, Object> source = n.source();
                Map<String, Object> item = new LinkedHashMap<>();
                item.put("id", n.id());
                item.put("book", source.get("book"));
                // The Arabic page names the book in Arabic: «الكافي ٢», not «Al-Kafi-Volume-2».
                item.put("book_ar", source.get("book") instanceof String book
                        ? ArabicNames.book(book) : null);
                item.put("number", source.get("number"));
                item.put("volume", source.get("volume"));
                // Both languages, each with the two men marked: the page shows its own.
                Excerpt arabic = excerpt(source.get("arabic"), source.get("chain_people"), id, other);
                item.put("arabic", arabic.text());
                item.put("marks", arabic.marks());
                Excerpt english = excerpt(source.get("english"), source.get("chain_links_en"), id, other);
                item.put("english", english.text());
                item.put("marks_en", english.marks());
                out.add(item);
            }
        } catch (Exception e) {
            payload.put("ok", false);
            return new ResponseEntity<>(payload, HttpStatus.SERVICE_UNAVAILABLE);
        }
        payload.put("ok", true);
        payload.put("total", all.size());
        payload.put("page", Math.max(page, 1));
        payload.put("more", from + slice.size() < all.size());
        payload.put("narrations", out);
        return new ResponseEntity<>(payload, HttpStatus.OK);
    }

    /** The opening of a narration, and where in it the two men stand. */
    record Excerpt(String text, List<List<Integer>> marks) {
    }

    /** Cut after the later of the two men, at a word, never inside one. */
    static Excerpt excerpt(Object text, Object chain, String id, String other) {
        List<int[]> marks = marks(text, chain, id, other);
        int reach = marks.stream().mapToInt(m -> m[1]).max().orElse(0);
        String cut = clip(text, reach);
        List<List<Integer>> shown = new ArrayList<>();
        for (int[] m : marks) {
            if (m[1] <= cut.length()) {
                shown.add(List.of(m[0], m[1]));
            }
        }
        return new Excerpt(cut, shown);
    }

    /**
     * The opening of a narration: at least {@code SNIPPET} characters, or past {@code reach}
     * (the end of the later of the two men) by a little, and cut at a space, not mid-word.
     * Not stripped first: the chain offsets count from the text's first character.
     */
    static String clip(Object text, int reach) {
        String value = text == null ? "" : String.valueOf(text);
        int want = Math.min(Math.max(SNIPPET, reach + 60), SNIPPET * 3);
        if (value.length() <= want) {
            return value;
        }
        int cut = value.lastIndexOf(' ', want);
        if (cut <= Math.max(reach, want / 2)) {
            cut = want;
        }
        return value.substring(0, cut) + " …";
    }

    /**
     * The spans of the two men in a narration's resolved chain, in order. The English offsets
     * count from the trimmed text (see ChainLinks.linkBody), so a span that does not cover its
     * own name is tried past the text's leading space, and left unmarked if it still does not.
     */
    static List<int[]> marks(Object text, Object chain, String id, String other) {
        List<int[]> out = new ArrayList<>();
        String value = text == null ? "" : String.valueOf(text);
        int lead = 0;
        while (lead < value.length() && value.charAt(lead) <= ' ') {
            lead++;
        }
        if (!(chain instanceof List<?> spans)) {
            return out;
        }
        for (Object span : spans) {
            if (span instanceof Map<?, ?> m && (id.equals(m.get("p")) || other.equals(m.get("p")))
                    && m.get("s") instanceof Number s && m.get("e") instanceof Number e) {
                String name = m.get("t") instanceof String t ? t : "";
                for (int shift : new int[] {0, lead}) {
                    int start = s.intValue() + shift;
                    int end = e.intValue() + shift;
                    if (start >= 0 && end <= value.length() && start < end
                            && (name.isEmpty() || value.startsWith(name, start) && name.length() == end - start)) {
                        out.add(new int[] {start, end});
                        break;
                    }
                }
            }
        }
        out.sort((a, b) -> Integer.compare(a[0], b[0]));
        return out;
    }

    // Which of the Fourteen an id names, for the two client surfaces that would otherwise
    // read «kind: imam» and call the Prophet an Imam.
    @Autowired
    private com.rewayaat.service.Honorifics honorifics;

    @Autowired
    private com.rewayaat.service.FamilyChains familyChains;

    /**
     * The little the preview card needs, and nothing else.
     *
     * <p>A reader who taps a name in an isnād wants to know who the man was before deciding
     * to leave the hadith. The full document answers that and also carries every entry: for
     * Zurāra that is 91 KB, most of it al-Kashshī's thirty-eight pages, and no phone should
     * fetch it to show six lines. This carries the name, what the books call him, where and
     * when he lived, and how much is written about him.
     */
    @CrossOrigin(origins = {"*"}, allowCredentials = "false")
    @RequestMapping(value = "/v1/narrators/{id}/preview", method = RequestMethod.GET,
                    produces = "application/json")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> preview(
            @Parameter(name = "id", description = "The permanent narrator id, «n000515»",
                       required = true)
            @PathVariable("id") String id) {
        Map<String, Object> narrator = narratorService.getNarrator(id);
        if (narrator == null) {
            Map<String, Object> missing = new LinkedHashMap<>();
            missing.put("ok", false);
            return new ResponseEntity<>(missing, HttpStatus.NOT_FOUND);
        }
        Map<String, Object> brief = briefOf(narrator);
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("ok", true);
        payload.put("narrator", brief);
        return new ResponseEntity<>(payload, HttpStatus.OK);
    }

    /**
     * The same brief for a whole isnād at once.
     *
     * <p>The rijāl panel draws every man a chain names, and asking for them one at a time
     * would be eight round trips to show one narration. The projection is the preview's
     * own, through the same helper, so a brief fetched here fills the preview card's cache
     * and the card then costs nothing. An id no narrator holds is simply absent from the
     * answer rather than failing the rest, and the list is capped because the parameter is
     * a reader's to write: no real isnād is near forty names.
     */
    @CrossOrigin(origins = {"*"}, allowCredentials = "false")
    @RequestMapping(value = "/v1/narrators/briefs", method = RequestMethod.GET,
                    produces = "application/json")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> briefs(
            @Parameter(name = "ids", description = "Comma-separated narrator ids, at most 40",
                       required = true)
            @RequestParam(value = "ids", defaultValue = "") String ids) {
        Map<String, Object> found = new LinkedHashMap<>();
        Set<String> wanted = new LinkedHashSet<>();
        for (String id : ids.split(",")) {
            String trimmed = id.trim();
            if (!trimmed.isEmpty() && wanted.size() < MAX_BRIEFS) {
                wanted.add(trimmed);
            }
        }
        for (String id : wanted) {
            Map<String, Object> narrator = narratorService.getNarrator(id);
            if (narrator != null) {
                found.put(id, briefOf(narrator));
            }
        }
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("ok", true);
        payload.put("narrators", found);
        return new ResponseEntity<>(payload, HttpStatus.OK);
    }

    /**
     * The fields a card needs of a man, whichever endpoint is asking.
     *
     * <p>One list, because the preview card and the rijāl panel share a browser cache and
     * a brief from either must be usable by both.
     */
    @SuppressWarnings("unchecked")
    private static Map<String, Object> dressed(Map<?, ?> man) {
        return com.rewayaat.service.Honorifics.dressed((Map<String, Object>) man);
    }

    private Map<String, Object> briefOf(Map<String, Object> narrator) {
        Map<String, Object> brief = new LinkedHashMap<>();
        for (String field : new String[]{"person_id", "display_ar", "display_en", "slug",
                                         "said_by", "standing", "standing_rests_on", "life",
                                         "entry_count", "kind", "moved_to", "imam_ordinals"}) {
            if (narrator.get(field) != null) {
                brief.put(field, narrator.get(field));
            }
        }
        // Prophet, Imam or Fāṭima — the index files all three as «imam» and the card and
        // the chain panel each need to say which.
        String house = honorifics.houseOf(narrator.get("person_id"));
        if (house != null) {
            brief.put("house", house);
        }
        // The seal's ring and the card's footer: narrations his name stands in.
        brief.put("chains", prominent.chainsOf(String.valueOf(narrator.get("person_id"))));
        brief.put("book_count", narrator.get("books") instanceof List<?> books ? books.size() : 0);
        return com.rewayaat.service.Honorifics.dressed(brief);
    }

    @CrossOrigin(origins = {"*"}, allowCredentials = "false")
    @Operation(summary = "Get a narrator by his permanent id")
    @ApiResponses(value = {
            @ApiResponse(responseCode = "200", description = "The narrator, with what each book says of him"),
            @ApiResponse(responseCode = "404", description = "No narrator of that id")
    })
    @RequestMapping(value = "/v1/narrators/{id}", method = RequestMethod.GET, produces = "application/json")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> getNarrator(
            @Parameter(name = "id", description = "The permanent narrator id, «n000515»", required = true)
            @PathVariable("id") String id) {
        Map<String, Object> narrator = narratorService.getNarrator(id);
        if (narrator == null) {
            Map<String, Object> missing = new LinkedHashMap<>();
            missing.put("ok", false);
            missing.put("message", messages.say("api.narrator.notFound"));
            return new ResponseEntity<>(missing, HttpStatus.NOT_FOUND);
        }
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("ok", true);
        payload.put("narrator", narrator);
        return new ResponseEntity<>(payload, HttpStatus.OK);
    }

    @CrossOrigin(origins = {"*"}, allowCredentials = "false")
    @Operation(summary = "Search narrators by any name a book heads them under")
    @ApiResponses(@ApiResponse(responseCode = "200", description = "Matching narrators"))
    @RequestMapping(value = "/v1/narrators", method = RequestMethod.GET, produces = "application/json")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> searchNarrators(
            @Parameter(name = "q", description = "A name, in Arabic or transliterated")
            @RequestParam(value = "q", defaultValue = "") String query,
            @Parameter(name = "page", description = "Page number, from 1")
            @RequestParam(value = "page", defaultValue = "1") int page,
            @Parameter(name = "per_page", description = "Results per page, at most 50")
            @RequestParam(value = "per_page", defaultValue = "20") int perPage,
            @Parameter(name = "with_chains", description = "Add «chains», the number of narrations he stands in, to each narrator")
            @RequestParam(value = "with_chains", defaultValue = "false") boolean withChains) {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("ok", true);
        payload.putAll(narratorService.search(query, page, perPage));
        payload.computeIfPresent("narrators", (key, rows) -> rows instanceof List<?> men
                ? men.stream().map(man -> man instanceof Map<?, ?> row ? dressed(row) : man).toList() : rows);
        if (withChains && payload.get("narrators") instanceof List<?> found) {
            // A cached count each, at most one page of them; the search box asks for eight.
            // Off by default so the callers that never show it pay nothing.
            for (Object row : found) {
                if (row instanceof Map<?, ?> m) {
                    @SuppressWarnings("unchecked")
                    Map<String, Object> narrator = (Map<String, Object>) m;
                    narrator.put("chains", prominent.chainsOf(String.valueOf(narrator.get("person_id"))));
                }
            }
        }
        return new ResponseEntity<>(payload, HttpStatus.OK);
    }
}
