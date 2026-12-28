package com.rewayaat.service;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.aggregations.StringTermsBucket;
import co.elastic.clients.elasticsearch._types.query_dsl.FieldValueFactorModifier;
import co.elastic.clients.elasticsearch._types.query_dsl.FunctionBoostMode;
import co.elastic.clients.elasticsearch._types.query_dsl.FunctionScoreMode;
import co.elastic.clients.elasticsearch._types.query_dsl.Operator;
import co.elastic.clients.elasticsearch._types.query_dsl.TextQueryType;
import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;
import com.rewayaat.core.CorpusKinds;
import com.rewayaat.core.data.HadithObject;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.rewayaat.config.ESClientProvider;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Reads narrators out of the narrator index.
 *
 * A narrator document is one man as the eight Rijal books have him: his names, an `entries`
 * record for each entry a book heads him under — the book, its page, its own words — and the
 * verdicts, each pointing back at the entry it was read from. The index is built by
 * scripts/narrators/index_people.py from the decision record, so the service only reads.
 *
 * The document id is the permanent person id, which survives a rebuild.
 */
@Service
public class NarratorService {

    private static final Logger LOGGER = LoggerFactory.getLogger(NarratorService.class);
    private static final int MAX_PAGE_SIZE = 50;
    /** More people than any one man's teachers and pupils. */
    static final int LONGEST_LIST = 5000;

    /**
     * The names a query is tried against, a heading weighing more than a name an entry merely
     * mentions. The same list serves all three readings of the query, so that what raises one
     * man over another is how exactly he answers to the name, not which reading reached him.
     */
    private static final List<String> NAME_FIELDS = List.of(
            "display_ar^4", "display_en^4", "names_ar^2", "names_en^2",
            "normalized_ar", "normalized_en", "kunyahs_ar", "titles");

    /**
     * The same names read loosely, the way a reader actually types them.
     *
     * In Arabic «عبدالله» joined and «عبد الله» apart are one name, and so are «حسين» and
     * «الحسين», «أبي» and «أبو»: a scholar typing «سعد بن عبدالله» or «فضل بن شاذان» was
     * told nobody by that name is in the books. In English the vowels are the translator's
     * guess at an unvowelled script — Hamiri for Ḥimyarī, 'Aqda for ʿUqda, Harith for
     * Ḥurayth — and «b.», «bin» and «ibn» are one word, so each name is also kept as its
     * consonants (scripts/search/narrators_mapping.json, english_skeleton). These are
     * matched whole, with no edit allowed: the reading itself is the tolerance.
     */
    private static final List<String> LOOSE_FIELDS = List.of(
            "display_ar.loose^4", "names_ar.loose^2", "headings_ar.loose^2", "search_ar.loose^2",
            "normalized_ar.loose", "kunyahs_ar.loose", "titles.loose",
            "display_en.skel^4", "names_en.skel^2", "normalized_en.skel");

    /**
     * Names read from their first word, so a query can be asked to begin one.
     *
     * «Zurara» is the first word of Zurāra b. Aʿyan's name and the last of «ʿUbayd b.
     * Zurāra»'s. Matched anywhere, the sons came first, being shorter names; asked to begin
     * the name, the query reaches the man himself.
     */
    private static final List<String> LEAD_FIELDS = List.of(
            "display_ar.lead", "names_ar.lead", "headings_ar.lead", "search_ar.lead",
            "display_en.lead", "names_en.lead", "normalized_en.lead");

    /**
     * Names read whole, from the first word to the last, so a query can be asked to be one.
     *
     * Asked only to begin a name, «محمد بن مسعود العياشي» found al-ʿAyyāshī's son first:
     * «جعفر بن محمد بن مسعود العياشي» is the son's heading, and a heading weighs more than the
     * alias under which the father holds the very words searched for. Nor did beginning the
     * name settle «عثمان بن سعيد», which his son's heading holds too, or «النجاشي», a word in
     * twenty names and the whole of one, al-Khoei's heading for the author of the Rijāl. A man
     * who answers to the query exactly, every word and nothing more, is the man meant far more
     * often than one whose name merely contains it.
     *
     * Two tiers, as in the books: a heading is a book saying «this entry is this man», an alias
     * only a name he is also called by, so a heading wins the tie — «ابن قولويه» is the heading
     * al-Khoei files Jaʿfar b. Muḥammad under, and his father is merely the son of a Qūlawayh.
     * The score is a constant, not a match score, so that among the men who answer exactly it
     * is still how much the books and chains say of each that decides; without that, al-Khazzāz
     * came before al-ʿAṭṭār for «محمد بن يحيى» because al-Khoei heads one entry with the bare
     * name.
     */
    private static final List<String> WHOLE_HEADING_FIELDS = List.of(
            "display_ar.whole", "headings_ar.whole", "display_en.whole");
    private static final List<String> WHOLE_NAME_FIELDS = List.of(
            "names_ar.whole", "titles.whole", "names_en.whole", "normalized_en.whole",
            "nisbas_ar.whole", "nisbas_en.whole");
    // Large beside the match scores, which run to a few hundred, so that among the men who
    // answer a name exactly it is how much the books and chains say of each that decides, and
    // a heading wins only when the two are close. A man headed by the name is not counted
    // again as also holding it as an alias.
    private static final float WHOLE_HEADING_BOOST = 1000.0f;
    private static final float WHOLE_NAME_BOOST = 800.0f;

    /**
     * Whether a whole-name match means anything for this query.
     *
     * One word by itself is usually an ism, and an ism held whole is a stub: al-Khoei heads
     * an entry «يونس» for a man he cannot identify, and the reader typing «يونس» means
     * Yūnus b. ʿAbd al-Raḥmān. A nisba or a laqab is different — «النجاشي», «al-Tatari»,
     * «Ayyashi» — and so is any name of two words or more.
     */
    static boolean wholeNameMatters(String text) {
        String trimmed = text.trim();
        if (trimmed.split("\\s+").length >= 2) {
            return true;
        }
        if (trimmed.startsWith("ال") || trimmed.toLowerCase(java.util.Locale.ROOT).matches("^(al|el)-.+")) {
            return true;
        }
        // a transliterated nisba: Najashi, Ayyashi, Tatari — not Ali or Abi
        return trimmed.matches("[A-Za-z'’ʿ]{5,}") && trimmed.toLowerCase(java.util.Locale.ROOT).endsWith("i");
    }

    @Value("${narrator.index:rewayaat_narrators}")
    private String indexName;

    @Value("${narrator.enabled:true}")
    private boolean enabled;

    // Whole narrator records, about 63 KB each once held as maps (measured 2026-11-06).
    // Sized to the 1 GiB heap, not to the index: at 5,000 this cache and the similar-hadith
    // one together outgrew the heap once crawlers walked both the English and the Arabic
    // site, and the pods spent their CPU in a garbage collector that could free nothing. A
    // miss is one Elasticsearch get, and a crawler sweeping every man rarely hits anyway.
    private final Cache<String, Map<String, Object>> cache = Caffeine.newBuilder()
            .maximumSize(2000)
            .expireAfterWrite(Duration.ofHours(6))
            .build();

    private final Cache<String, Map<String, Object>> nameCache = Caffeine.newBuilder()
            .maximumSize(5000)
            .expireAfterWrite(Duration.ofHours(6))
            .build();

    // The pointer a namesake's page shows reads a few hundred narrations; 12,000 pages can
    // ask for it, and a crawler sweeping them must not run that read each time. Small
    // entries: a man id and a count, at most three per page.
    private final Cache<String, List<Map<String, Object>>> linkedCache = Caffeine.newBuilder()
            .maximumSize(20000)
            .expireAfterWrite(Duration.ofHours(6))
            .build();

    /** One narrator by his permanent id, or null where the index does not hold him. */
    public Map<String, Object> getNarrator(String personId) {
        if (!enabled || personId == null || personId.trim().isEmpty()) {
            return null;
        }
        String id = personId.trim();
        Map<String, Object> cached = cache.getIfPresent(id);
        if (cached != null) {
            return cached;
        }
        try (ESClientProvider provider = new ESClientProvider()) {
            @SuppressWarnings("unchecked")
            GetResponse<Map> response = provider.client()
                    .get(g -> g.index(indexName).id(id), Map.class);
            if (!response.found() || response.source() == null) {
                return null;
            }
            @SuppressWarnings("unchecked")
            Map<String, Object> source = (Map<String, Object>) response.source();
            cache.put(id, source);
            return source;
        } catch (Exception e) {
            LOGGER.warn("Could not read narrator {}: {}", id, e.getMessage());
            return null;
        }
    }

    /**
     * The names and page slugs of several narrators at once, without their entries.
     *
     * <p>A chain of twelve steps needs twelve names, and a narrator document is mostly
     * entries - the books' own words, page after page - none of which a chain wants. One
     * multi-get that includes only the name fields costs the same round trip as fetching a
     * single man and a fraction of the bytes. An id the index does not hold is left out of
     * the answer rather than mapped to null, so a caller can tell "unknown" from "unnamed".
     */
    public Map<String, Map<String, Object>> names(java.util.Collection<String> personIds) {
        Map<String, Map<String, Object>> found = new LinkedHashMap<>();
        if (!enabled || personIds == null || personIds.isEmpty()) {
            return found;
        }
        List<String> missing = new ArrayList<>();
        for (String id : new java.util.LinkedHashSet<>(personIds)) {
            if (id == null || id.isBlank()) {
                continue;
            }
            Map<String, Object> known = nameCache.getIfPresent(id);
            if (known != null) {
                found.put(id, known);
            } else {
                missing.add(id);
            }
        }
        if (missing.isEmpty()) {
            return found;
        }
        try (ESClientProvider provider = new ESClientProvider()) {
            co.elastic.clients.elasticsearch.core.MgetResponse<Map> response = provider.client()
                    .mget(m -> m.index(indexName).ids(missing).sourceIncludes(
                            List.of("person_id", "display_ar", "display_en", "slug", "moved_to")),
                            Map.class);
            for (co.elastic.clients.elasticsearch.core.mget.MultiGetResponseItem<Map> item
                    : response.docs()) {
                if (item.isFailure() || item.result() == null || !item.result().found()
                        || item.result().source() == null) {
                    continue;
                }
                @SuppressWarnings("unchecked")
                Map<String, Object> source = (Map<String, Object>) item.result().source();
                nameCache.put(item.result().id(), source);
                found.put(item.result().id(), source);
            }
        } catch (Exception e) {
            LOGGER.warn("Could not read narrator names {}: {}", missing, e.getMessage());
        }
        return found;
    }

    /**
     * Narrators whose names answer to a query, the fullest entries first.
     *
     * A man is searched for by every form the books head him under, in Arabic or in
     * transliteration, so «الآدمي» and «Sahl b. Ziyad» both reach the same person.
     */
    public Map<String, Object> search(String query, int page, int pageSize) {
        return search(query, page, pageSize, null);
    }

    /** The same search, among these men alone where {@code among} is given. */
    Map<String, Object> search(String query, int page, int pageSize, java.util.Collection<String> among) {
        Map<String, Object> empty = new LinkedHashMap<>();
        empty.put("total", 0);
        empty.put("narrators", new ArrayList<>());
        if (!enabled || query == null || query.trim().isEmpty() || among != null && among.isEmpty()) {
            return empty;
        }
        String text = query.trim();
        // A man's own lists are filtered whole; everyone else is read a page at a time.
        int size = Math.min(Math.max(pageSize, 1), among == null ? MAX_PAGE_SIZE : LONGEST_LIST);
        int from = Math.max(page - 1, 0) * size;
        boolean whole = wholeNameMatters(text);
        try (ESClientProvider provider = new ESClientProvider()) {
            SearchResponse<Map> response = provider.client().search(s -> s
                    .index(indexName)
                    .from(from)
                    .size(size)
                    // Transliteration is never settled — Zurara, Zurarah, Zurāra — and Arabic
                    // headings differ by a letter as often as by a word, so a name is matched
                    // with one edit allowed.
                    //
                    // The match alone ranks badly: «عمير بن زرارة», a man named once in a chain,
                    // holds the word Zurara in a shorter field than Zurara b. A'yan's own heading
                    // and so scores above him. How much the books write about a man is the best
                    // guide to which one a reader means, so the score is weighted by how many
                    // entries he holds — by its logarithm, so that eleven entries count for more
                    // than one without a famous man swallowing every query near his name.
                    // A document carrying «moved_to» is somebody else's — one of the fourteen
                    // under a narrator's identifier. It stays in the index so its links keep
                    // working and the page can send the reader to the roster, but a search
                    // must not answer «zurara» or «ali» with three cards for the same man.
                    //
                    // A scholar of the sixth century or later, whom al-Khoei lists from Muntajab
                    // al-Dīn or Amal al-Āmil, keeps his page but is no narrator: none of them
                    // stands in a chain of this corpus.
                    .query(q -> q.bool(b -> b
                            .mustNot(n -> n.exists(e -> e.field("moved_to")))
                            .mustNot(n -> n.term(t -> t.field("kind").value("scholar")))
                            .filter(among == null ? List.of() : List.of(
                                    co.elastic.clients.elasticsearch._types.query_dsl.Query.of(
                                            f -> f.ids(i -> i.values(List.copyOf(among))))))
                            .should(beginsOrIsTheName(text, whole))
                            .must(top -> top.functionScore(fs -> fs
                            // Three readings of the same name, the best of them scoring. The
                            // first finds the man, the other two decide which man when several
                            // answer: a name spelt exactly as he is filed is worth more than
                            // one an edit away, and a name whose words run in his order more
                            // than one that merely holds them.
                            //
                            // Without them a search for «أحمد بن عبدون» answered with Ahmad b.
                            // Abdus al-Khalanji, a different man of no standing, because
                            // «عبدون» is one edit from «عبدوس» and a heading is worth four
                            // times an alias — while Ibn Abdun, whose aliases carry the query
                            // verbatim, came second, and a third man whose heading *is* the
                            // query came third, held down by having fewer entries. Measured
                            // over 686 lookups: a name that is one of a man's aliases brought
                            // him back first 81% of the time, and 90% with these.
                            .query(inner -> inner.bool(alt -> alt
                            .minimumShouldMatch("1")
                            .should(near -> near.multiMatch(m -> m
                                    .query(text)
                                    // «AUTO» allows two edits past five letters, and at two
                                    // edits «zurara» reaches «hurasa» and «zuraqan»: a search
                                    // for Zurara returned Abu Hurasa and Qurazah b. Ka'b.
                                    // One edit up to eight letters, and the first letter
                                    // fixed, keeps the spellings that vary and drops the men
                                    // who merely rhyme.
                                    .fuzziness("AUTO:4,8")
                                    .prefixLength(1)
                                    // Every word, not any word. «ibn abi umayr» matched
                                    // 10,000 men because «ibn» is in nearly every name.
                                    .operator(Operator.And)
                                    .fields(NAME_FIELDS)))
                            .should(exact -> exact.multiMatch(m -> m
                                    .query(text)
                                    .operator(Operator.And)
                                    .fields(NAME_FIELDS)
                                    .boost(6.0f)))
                            .should(ordered -> ordered.multiMatch(m -> m
                                    .query(text)
                                    .type(TextQueryType.Phrase)
                                    .fields(NAME_FIELDS)
                                    .boost(4.0f)))
                            .should(loose -> loose.multiMatch(m -> m
                                    .query(text)
                                    .operator(Operator.And)
                                    .fields(LOOSE_FIELDS)
                                    .boost(3.0f)))
                            .should(lead -> lead.multiMatch(m -> m
                                    .query(text)
                                    .type(TextQueryType.Phrase)
                                    .fields(LEAD_FIELDS)
                                    .boost(8.0f)))
                            // The search box asks after every letter, so the last word is
                            // usually half typed: «علي بن إبراه» is three letters short of
                            // «إبراهيم», past the one edit the match above allows, and found
                            // nobody. Every word but the last must be there; the last one
                            // only has to begin a word of the name.
                            .should(typed -> typed.multiMatch(m -> m
                                    .query(text)
                                    .type(TextQueryType.BoolPrefix)
                                    .operator(Operator.And)
                                    .fields(NAME_FIELDS)
                                    .boost(2.0f)))
                            .should(whole ? List.of(
                                    wholeName(text, WHOLE_HEADING_FIELDS, List.of(), WHOLE_HEADING_BOOST),
                                    wholeName(text, WHOLE_NAME_FIELDS, WHOLE_HEADING_FIELDS,
                                            WHOLE_NAME_BOOST))
                                    : List.of())))
                            // Entries say how much the books wrote about a man; chains say how
                            // often this corpus names him. «محمد بن يحيى» is a dozen men with
                            // six entries apiece, and the one a reader of al-Kāfī means stands in
                            // 4,204 of its chains — he came sixth when entries alone decided.
                            // Halved, so a famous man still needs to answer to the name.
                            .functions(f -> f.fieldValueFactor(v -> v
                                    .field("entry_count")
                                    .modifier(FieldValueFactorModifier.Log1p)
                                    .missing(1.0)))
                            .functions(f -> f.fieldValueFactor(v -> v
                                    .field("chain_count")
                                    .modifier(FieldValueFactorModifier.Log1p)
                                    .missing(0.0))
                                    .weight(0.5))
                            // The authors of the rijāl books stand in few chains, but the
                            // books cite them by the one name a reader types: «قال النجاشي»
                            // 1,996 times, «ذكره الكشي» 1,128. Counted only for a man who
                            // answers the query whole, so al-Ṣadūq's citations do not lift
                            // him for «علي بن الحسين», which is merely inside his name.
                            .functions(whole ? List.of(co.elastic.clients.elasticsearch._types.query_dsl
                                    .FunctionScore.of(f -> f
                                    .filter(fl -> fl.multiMatch(m -> m.query(text)
                                            .type(TextQueryType.Phrase).fields(ALL_WHOLE_FIELDS)))
                                    .fieldValueFactor(v -> v.field("cited_count")
                                            .modifier(FieldValueFactorModifier.Log1p).missing(0.0))
                                    .weight(0.5)))
                                    : List.of())
                            .scoreMode(FunctionScoreMode.Sum)
                            .boostMode(FunctionBoostMode.Multiply)))))
                    // a result row needs the names and the counts, not every entry's full text
                    .source(src -> src.filter(f -> among == null
                            ? f.excludes("entries", "narrated_from", "narrated_to")
                            : f.includes(NameMatch.FIELDS))), Map.class);

            List<Map<String, Object>> narrators = new ArrayList<>();
            for (Hit<Map> hit : response.hits().hits()) {
                if (hit.source() == null) {
                    continue;
                }
                @SuppressWarnings("unchecked")
                Map<String, Object> source = (Map<String, Object>) hit.source();
                // «Bazanti» answers with «Ahmad ibn Muhammad ibn Abi Nasr»: say by which name.
                source.put("matched", NameMatch.why(source, text));
                narrators.add(source);
            }
            Map<String, Object> result = new LinkedHashMap<>();
            result.put("total", response.hits().total() == null ? narrators.size()
                    : response.hits().total().value());
            result.put("page", Math.max(page, 1));
            result.put("page_size", size);
            result.put("narrators", narrators);
            long total = response.hits().total() == null ? narrators.size()
                    : response.hits().total().value();
            result.put("named", among != null || names(provider, text, total));
            return result;
        } catch (Exception e) {
            LOGGER.warn("Narrator search failed for «{}»: {}", text, e.getMessage());
            return empty;
        }
    }

    private static final List<String> ALL_WHOLE_FIELDS = java.util.stream.Stream
            .concat(WHOLE_HEADING_FIELDS.stream(), WHOLE_NAME_FIELDS.stream()).toList();

    /**
     * Above every score the match and the books can give, for a man whose name the query
     * begins or is.
     *
     * Everything else in the score is multiplied by how much the books and chains say of a
     * man, and that factor runs from under one to seven. A man whose name merely holds the
     * query somewhere inside it, but who is much written about, outscored men whose names
     * begin with it: «علي بن إبراهيم» put Muḥammad b. ʿAlī b. Ibrāhīm, fifteen entries,
     * above six men named ʿAlī b. Ibrāhīm, and over 400 names that begin exactly one man's
     * heading and sit inside others', that man came first 45% of the time. Added outside the
     * product, the same for every man who qualifies, it orders the two kinds of answer
     * without touching the order within either.
     */
    static final float BEGINS_THE_NAME = 1_000_000.0f;

    private static co.elastic.clients.elasticsearch._types.query_dsl.Query beginsOrIsTheName(
            String text, boolean whole) {
        List<String> fields = whole
                ? java.util.stream.Stream.concat(LEAD_FIELDS.stream(), ALL_WHOLE_FIELDS.stream()).toList()
                : LEAD_FIELDS;
        // The name begins with what was typed, its last word possibly still half written.
        // Two readings of that, because the fields that know where a name begins also rewrite
        // it: the Arabic drops a word's «ال» once two letters follow it, so «الكوفي» is stored
        // «كوفي» and a half-typed «الك» began nothing; the English keeps consonants only, «sh»
        // as one letter, so «ahmad ibn bas» did not begin «Ahmad ibn Bashir». The Arabic half
        // word is sent without its «ال», and the English is also matched against the heading
        // as written.
        String leadText = withoutArticleOnLastWord(text);
        return co.elastic.clients.elasticsearch._types.query_dsl.Query.of(q -> q.constantScore(c -> c
                .filter(f -> f.bool(b -> b
                        .should(s -> s.multiMatch(m -> m.query(text).type(TextQueryType.Phrase).fields(fields)))
                        // a one-letter half word expands to every word it begins, not the first
                        // fifty: «محمد بن الح» is «ح» here, and fifty stopped short of «حسن»
                        .should(s -> s.multiMatch(m -> m.query(leadText).type(TextQueryType.PhrasePrefix)
                                .maxExpansions(2000).fields(LEAD_FIELDS)))
                        .should(s -> s.prefix(p -> p.field("display_en.keyword").value(text.trim())
                                .caseInsensitive(true)))
                        .minimumShouldMatch("1")))
                .boost(BEGINS_THE_NAME)));
    }

    /** «علي بن إبراهيم الك» → «علي بن إبراهيم ك»: the article off a half-typed last word. */
    static String withoutArticleOnLastWord(String text) {
        String trimmed = text.trim();
        int cut = trimmed.lastIndexOf(' ') + 1;
        String last = trimmed.substring(cut);
        String before = trimmed.substring(0, cut).trim();
        // «عبد الر»: these fields join «عبد ال…» into one word, «عبدالرحمن», so the article
        // after «عبد» or «عبيد» is part of the name and stays
        boolean joined = before.endsWith("عبد") || before.endsWith("عبيد");
        if (!joined && last.length() > 2 && (last.startsWith("ال") || last.startsWith("لل"))) {
            return trimmed.substring(0, cut) + last.substring(2);
        }
        return trimmed;
    }

    /** A constant for answering the query whole in «fields» and not in «unless». */
    private static co.elastic.clients.elasticsearch._types.query_dsl.Query wholeName(
            String text, List<String> fields, List<String> unless, float boost) {
        return co.elastic.clients.elasticsearch._types.query_dsl.Query.of(q -> q.constantScore(c -> c
                .filter(f -> f.bool(b -> {
                    b.must(m -> m.multiMatch(mm -> mm.query(text).type(TextQueryType.Phrase)
                            .fields(fields)));
                    if (!unless.isEmpty()) {
                        b.mustNot(m -> m.multiMatch(mm -> mm.query(text).type(TextQueryType.Phrase)
                                .fields(unless)));
                    }
                    return b;
                }))
                .boost(boost)));
    }

    /** More men than this answering a name exactly and it is a word, not a name. */
    private static final int NAMES_AT_MOST = 150;

    /**
     * Whether the query names somebody in particular, as opposed to being a common word.
     *
     * <p>The page used to decide from the total — past 150 men, «muhammad» is a word — but the
     * loose readings that let «Ibn Abi Omair» find Ibn Abī ʿUmayr also let it reach every
     * «Abu ʿUmar», and at 199 the strip offering the man vanished for the plainest English
     * query there is. A query of two words or more is a name. One word names somebody when
     * few men hold it as written, every word present and no edit allowed; a word nobody holds
     * as written («Omair») falls back to the total.
     */
    private boolean names(ESClientProvider provider, String text, long total) {
        if (text.trim().split("\\s+").length >= 2) {
            return true;
        }
        try {
            long exact = provider.client().count(c -> c
                    .index(indexName)
                    .query(q -> q.bool(b -> b
                            .mustNot(n -> n.exists(e -> e.field("moved_to")))
                            .mustNot(n -> n.term(t -> t.field("kind").value("scholar")))
                            .must(m -> m.multiMatch(mm -> mm
                                    .query(text)
                                    .operator(Operator.And)
                                    .fields(NAME_FIELDS)))))).count();
            return exact > 0 ? exact <= NAMES_AT_MOST : total <= NAMES_AT_MOST;
        } catch (Exception e) {
            LOGGER.debug("Could not count exact holders of «{}»: {}", text, e.getMessage());
            return false;
        }
    }

    /**
     * The narrations whose chain names this man.
     *
     * <p>This is a search by name, not a resolved chain: the chains are not yet linked to
     * people, so a narration is here because its text carries one of the forms the Rijal books
     * head him under. For a man with a distinctive name that is exactly right; for «Muhammad b.
     * Isa» it will gather more than one man, and the page says so rather than implying the
     * identity work is done. Only forms of three words or more are searched — a bare «Zurara»
     * would drag in every Zurara there is.
     *
     * @return the hits, the total, and the topic tags they carry, for the filter bar
     */
    public Map<String, Object> narrationsNaming(List<String> nameForms, String tag, String book,
                                                int page, int pageSize) {
        return narrationsNaming(nameForms, null, tag, book, page, pageSize);
    }

    /**
     * The narrations a man stands in, by the chain index where it knows him.
     *
     * <p>Searching his name forms was finding the wrong set twice over. Abū Baṣīr is
     * headed «يحيى بن أبي القاسم الحذاء» in the books and called «أبي بصير» in the
     * chains, so the name search found one narration where the chain index has 1,200.
     * Ibrāhīm b. Hāshim is reached as «أبيه» through most of al-Kāfī: 548 against 4,056.
     * And where the name is common the search picked up namesakes, which is what the
     * caveat under this tab has been apologising for.
     *
     * <p>So: the person id when the chain index has him, which is exact and complete and
     * agrees with the figure on his seal; his name forms only when it does not, which is
     * still better than showing a man nothing.
     */
    public Map<String, Object> narrationsNaming(List<String> nameForms, String personId,
                                                String tag, String book,
                                                int page, int pageSize) {
        Map<String, Object> empty = new LinkedHashMap<>();
        empty.put("total", 0L);
        empty.put("hits", new ArrayList<>());
        empty.put("tags", new ArrayList<>());
        List<String> forms = distinctive(nameForms);
        String byId = personId == null ? "" : personId.trim();
        if (forms.isEmpty() && byId.isEmpty()) {
            return empty;
        }
        int size = Math.min(Math.max(pageSize, 1), 50);
        int from = Math.max(page - 1, 0) * size;
        String wanted = tag == null ? "" : tag.trim();
        String wantedBook = book == null ? "" : book.trim();
        try (ESClientProvider provider = new ESClientProvider()) {
            ElasticsearchClient client = provider.client();
            SearchResponse<Map> response = client.search(s -> s
                    .index(ESClientProvider.INDEX)
                    .from(from)
                    .size(size)
                    // «*_ar» as well, or the card asks for the Arabic of a book title and
                    // finds nothing: an Arabic page was labelling «الكتاب» and then printing
                    // «Man Lā Yaḥḍuruh al-Faqīh», «الباب» and «The Prayer of the Two Eids».
                    // The translations are in the index; this query simply did not fetch them.
                    .source(src -> src.filter(f -> f.includes(
                            "book", "number", "english", "arabic", "notes", "volume", "part",
                            "section", "chapter", "source", "edition", "publisher",
                            "topic_tags", "llm_similar", "*_ar", "chain_links",
                            "chain_links_en", "chain_people")))
                    .query(q -> q.bool(b -> {
                        // al-Ṣadūq's mashyakha names men too, but its entries are not their narrations
                        b.mustNot(CorpusKinds.notANarration());
                        if (!byId.isEmpty()) {
                            b.filter(f -> f.term(t -> t.field("chain_links.p.keyword").value(byId)));
                        } else {
                            for (String form : forms) {
                                b.should(sh -> sh.matchPhrase(m -> m.field("arabic").query(form)));
                            }
                            b.minimumShouldMatch("1");
                        }
                        if (!wanted.isEmpty()) {
                            b.filter(f -> f.term(t -> t.field("topic_tags").value(wanted)));
                        }
                        if (!wantedBook.isEmpty()) {
                            b.filter(f -> f.term(t -> t.field("book").value(wantedBook)));
                        }
                        return b;
                    }))
                    .aggregations("tags", a -> a.terms(t -> t.field("topic_tags").size(18)))
                    .aggregations("books", a -> a.terms(t -> t.field("book").size(8))),
                    Map.class);

            List<Map<String, Object>> hits = new ArrayList<>();
            for (Hit<Map> hit : response.hits().hits()) {
                if (hit.source() != null) {
                    @SuppressWarnings("unchecked")
                    Map<String, Object> source = (Map<String, Object>) hit.source();
                    hits.add(Map.of("id", hit.id(), "source", source));
                }
            }
            List<Map<String, Object>> tags = new ArrayList<>();
            if (response.aggregations().get("tags") != null) {
                for (StringTermsBucket bucket : response.aggregations().get("tags")
                        .sterms().buckets().array()) {
                    tags.add(Map.of("label", bucket.key().stringValue(),
                            "count", bucket.docCount()));
                }
            }
            long found = response.hits().total() == null ? hits.size()
                    : response.hits().total().value();
            List<Map<String, Object>> books = new ArrayList<>();
            if (response.aggregations().get("books") != null) {
                for (StringTermsBucket bucket : response.aggregations().get("books")
                        .sterms().buckets().array()) {
                    // The share was hard-wired to nought here while the overview worked it
                    // out, so the same man's ledger read «61% in Al-Kāfi» on one tab and
                    // «0% in Al-Kāfi» on the next.
                    books.add(Map.of("book", bucket.key().stringValue(),
                            "count", bucket.docCount(),
                            "share", found == 0 ? 0
                                    : Math.round(bucket.docCount() * 100.0 / found)));
                }
            }
            Map<String, Object> out = new LinkedHashMap<>();
            out.put("total", found);
            out.put("hits", hits);
            out.put("tags", tags);
            out.put("books", books);
            out.put("searched_for", forms);
            return out;
        } catch (Exception e) {
            LOGGER.warn("Could not read narrations naming {}: {}", nameForms, e.getMessage());
            return empty;
        }
    }

    /**
     * How many narrations name him, and which books they sit in — without fetching any.
     *
     * <p>Where a man's narrations concentrate is a rijali fact in itself: 1,396 of Sahl b.
     * Ziyad's 1,504 are in al-Kafi, which is why a judgment on him moves so much of that book.
     */
    public Map<String, Object> narrationSummary(List<String> nameForms) {
        return narrationSummary(nameForms, null);
    }

    /** The same set the Narrations tab lists, counted: by person id where we have one. */
    public Map<String, Object> narrationSummary(List<String> nameForms, String personId) {
        Map<String, Object> summary = new LinkedHashMap<>();
        summary.put("total", 0L);
        summary.put("books", new ArrayList<>());
        List<String> forms = distinctive(nameForms);
        String byId = personId == null ? "" : personId.trim();
        if (forms.isEmpty() && byId.isEmpty()) {
            return summary;
        }
        try (ESClientProvider provider = new ESClientProvider()) {
            SearchResponse<Map> response = provider.client().search(s -> s
                    .index(ESClientProvider.INDEX)
                    .size(0)
                    .query(q -> q.bool(b -> {
                        b.mustNot(CorpusKinds.notANarration());
                        if (!byId.isEmpty()) {
                            return b.filter(f -> f.term(t ->
                                    t.field("chain_links.p.keyword").value(byId)));
                        }
                        for (String form : forms) {
                            b.should(sh -> sh.matchPhrase(m -> m.field("arabic").query(form)));
                        }
                        return b.minimumShouldMatch("1");
                    }))
                    .aggregations("books", a -> a.terms(t -> t.field("book").size(4))), Map.class);

            long total = response.hits().total() == null ? 0L : response.hits().total().value();
            List<Map<String, Object>> books = new ArrayList<>();
            if (response.aggregations().get("books") != null) {
                for (StringTermsBucket bucket : response.aggregations().get("books")
                        .sterms().buckets().array()) {
                    books.add(Map.of("book", bucket.key().stringValue(),
                            "count", bucket.docCount(),
                            "share", total == 0 ? 0 : Math.round(bucket.docCount() * 100.0 / total)));
                }
            }
            summary.put("total", total);
            summary.put("books", books);
            return summary;
        } catch (Exception e) {
            LOGGER.warn("Could not summarise narrations naming {}: {}", nameForms, e.getMessage());
            return summary;
        }
    }

    /**
     * The name forms worth searching a chain for.
     *
     * <p>Shortest first, and «X b. Y» at the least. A chain names a man the short way —
     * «سهل بن زياد» stands in 1,500 of them — while the Rijal books head him with his kunyah,
     * his nisbah and his city, and searching for those full headings found eight.
     *
     * <p>Which forms are safe to search is settled when the index is built, by how many
     * narrators answer to each ({@code search_ar}, index_people.searchable), not here by
     * counting words. A three-word rule looked safe and was not: a chain says «عن زرارة»,
     * so the rule found Zurara 84 narrations out of well over a thousand, while admitting
     * any three-word name that had strayed onto his record. One man holding the name is
     * what makes it his; length never was.
     */
    /** How many narrations printing a name are read to find whom the name is linked to. */
    static final int LINKED_SAMPLE = 300;

    /**
     * Whom the chains link his name to, when they link it to someone else.
     *
     * <p>A page the chain index never reaches used to count every narration whose text
     * printed his name, and list them as his. For a namesake of a famous man that is the
     * famous man's record: al-Khoei's Companion «محمد بن أبي عمير», a Syrian of the Prophet's
     * day, showed 464 of Ibn Abī ʿUmayr's narrations, and al-Bāqir's companion «سهل بن زياد»
     * showed 1,500 of al-Ādamī's. The resolver has already decided who those chains mean,
     * so this reads its decision: the spans of {@code chain_links} whose text is one of his
     * name forms, counted by the man each points at. It sends the reader to the man who
     * carries the name here, and never puts another man's narrations on this page.
     *
     * @return the men the name is linked to, most first: {@code person_id} and the number of
     *         sampled narrations that link the name to him. Empty when none is.
     */
    public List<Map<String, Object>> nameLinkedTo(List<String> nameForms, String selfId) {
        String key = selfId + "|" + String.join("|", nameForms == null ? List.of() : nameForms);
        List<Map<String, Object>> cached = linkedCache.getIfPresent(key);
        if (cached != null) {
            return cached;
        }
        List<Map<String, Object>> found = readLinkedTo(nameForms, selfId);
        linkedCache.put(key, found);
        return found;
    }

    private List<Map<String, Object>> readLinkedTo(List<String> nameForms, String selfId) {
        List<String> forms = distinctive(nameForms);
        if (forms.isEmpty()) {
            return List.of();
        }
        java.util.Set<String> folded = new java.util.HashSet<>();
        for (String form : forms) {
            folded.add(com.rewayaat.core.SimilarHadithRanking.normalizeArabic(form));
        }
        Map<String, Integer> counts = new LinkedHashMap<>();
        try (ESClientProvider provider = new ESClientProvider()) {
            SearchResponse<Map> response = provider.client().search(s -> s
                    .index(ESClientProvider.INDEX)
                    .size(LINKED_SAMPLE)
                    .source(src -> src.filter(f -> f.includes("chain_links")))
                    .query(q -> q.bool(b -> {
                        for (String form : forms) {
                            b.should(sh -> sh.matchPhrase(m -> m.field("arabic").query(form)));
                        }
                        return b.minimumShouldMatch("1");
                    })), Map.class);
            for (Hit<Map> hit : response.hits().hits()) {
                Object links = hit.source() == null ? null : hit.source().get("chain_links");
                if (!(links instanceof List<?> spans)) {
                    continue;
                }
                java.util.Set<String> inThis = new java.util.HashSet<>();
                for (Object span : spans) {
                    if (!(span instanceof Map<?, ?> link) || link.get("p") == null) {
                        continue;
                    }
                    String person = String.valueOf(link.get("p"));
                    if (person.equals(selfId) || !namesHim(link.get("t"), folded)) {
                        continue;
                    }
                    inThis.add(person);
                }
                inThis.forEach(person -> counts.merge(person, 1, Integer::sum));
            }
        } catch (Exception e) {
            LOGGER.warn("Could not read whom {} is linked to: {}", nameForms, e.getMessage());
            return List.of();
        }
        List<Map<String, Object>> out = new ArrayList<>();
        counts.entrySet().stream()
                .sorted((a, b) -> b.getValue() - a.getValue())
                .limit(3)
                .forEach(e -> out.add(Map.of("person_id", e.getKey(), "count", e.getValue())));
        return out;
    }

    /** A span's text is one of his name forms, read with or without a leading «و». */
    static boolean namesHim(Object spanText, java.util.Set<String> foldedForms) {
        if (spanText == null) {
            return false;
        }
        String text = com.rewayaat.core.SimilarHadithRanking.normalizeArabic(String.valueOf(spanText)).trim();
        if (foldedForms.contains(text)) {
            return true;
        }
        return text.startsWith("و") && foldedForms.contains(text.substring(1));
    }

    private List<String> distinctive(List<String> nameForms) {
        List<String> forms = new ArrayList<>();
        for (String form : nameForms == null ? List.<String>of() : nameForms) {
            if (form != null && !form.isBlank()) {
                forms.add(form.trim());
            }
        }
        forms.sort((a, b) -> a.length() - b.length());
        return forms.size() > 6 ? forms.subList(0, 6) : forms;
    }
}
