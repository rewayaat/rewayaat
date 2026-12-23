package com.rewayaat.controllers;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rewayaat.config.ESClientProvider;
import com.rewayaat.core.HadithDisplaySegmenter;
import com.rewayaat.service.BookCatalog;
import com.rewayaat.service.BookShelf;
import com.rewayaat.service.HadithCardFactory;
import com.rewayaat.service.QuranicInsightsService;
import com.rewayaat.service.SearchFacets;
import com.rewayaat.service.TopicLabelSource;
import io.swagger.v3.oas.annotations.Hidden;
import com.rewayaat.service.ArabicNames;
import com.rewayaat.service.LocaleDigits;
import com.rewayaat.service.PageLocale;
import com.rewayaat.service.StructuredData;
import org.springframework.context.MessageSource;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;

import java.io.IOException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.text.NumberFormat;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * Server-rendered book and chapter pages.
 *
 * <p>These are the pages the site was missing entirely. Without them nothing stood
 * between the home page and 32,519 narration pages: no URL could rank for a book or
 * chapter name, and the narrations themselves were reachable only from the XML sitemap,
 * so no internal link reached any of them. Every page here is plain server-rendered
 * HTML with real {@code <a href>} links, because the rest of the site renders its
 * content over XHR and a crawler that does not run scripts sees none of it.
 */
@Hidden
@Controller
public class BookPageController {

    private static final Logger LOGGER = LoggerFactory.getLogger(BookPageController.class);
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final String BASE_URL = HomeController.BASE_URL;

    private final MessageSource messages;

    /** Enough to be a useful chapter page without turning one into a 500-narration wall. */
    private static final int MAX_CHAPTER_NARRATIONS = 500;
    private static final int EXCERPT_CHARS = 220;

    private final BookCatalog catalog;
    private final HadithCardFactory cards;
    private final TopicLabelSource topicLabels;
    private final BookBlurbs blurbs = new BookBlurbs();

    private final QuranicInsightsService quranicInsights;
    private final SearchFacets searchFacets;

    public BookPageController(BookCatalog catalog, HadithCardFactory cards,
                              TopicLabelSource topicLabels, QuranicInsightsService quranicInsights,
                              MessageSource messages, SearchFacets searchFacets) {
        this.messages = messages;
        this.searchFacets = searchFacets;
        this.catalog = catalog;
        this.cards = cards;
        this.topicLabels = topicLabels;
        this.quranicInsights = quranicInsights;
    }

    @GetMapping("/books")
    public String booksIndex(Model model, HttpServletRequest request) {
        List<BookCatalog.Book> books = catalog.books();

        model.addAttribute("books", books);
        model.addAttribute("shelf", BookShelf.arrange(books));
        model.addAttribute("totalNarrations", books.stream().mapToLong(BookCatalog.Book::count).sum());
        PageLocale locale = PageLocale.of(request);
        model.addAttribute("seoTitle", msg(locale, "seo.books.title"));
        model.addAttribute("seoDescription", msg(locale, "seo.books.description"));
        locale.applyTo(model, "/books");
        model.addAttribute("jsonLd", booksIndexJsonLd(books));
        addBreadcrumbs(model, new LinkedHashMap<>(), locale);
        return "books";
    }

    @GetMapping("/books/{bookSlug}")
    public String bookPage(@PathVariable String bookSlug, Model model, HttpServletResponse response,
                           HttpServletRequest request)
            throws IOException {
        Optional<BookCatalog.Book> found = catalog.book(bookSlug);
        if (found.isEmpty()) {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return null;
        }
        BookCatalog.Book book = found.get();

        // One level at a time, and only levels that exist. Al-Kafi has eight volumes;
        // Al-Khisal has one, so a volume level there is a page with a single card on it,
        // and its 908 chapters listed flat made a 1.35MB document. Books fall through to
        // whichever level actually divides them.
        List<String> volumes = book.volumes();
        List<BookCatalog.Part> parts = book.parts();
        boolean useVolumes = volumes.size() > 1;
        // A part layer only earns its place when more than one part actually divides the
        // book. Three books are filed as one part named "Content" holding everything plus
        // an "Introduction" holding a single chapter, and this page's whole link list was
        // those two. The full part list is still what gets rendered when the layer stays:
        // a part that is not a page of its own is still the only link to its chapters.
        boolean useParts = !useVolumes && !book.pageParts().isEmpty();

        PageLocale locale = PageLocale.of(request);
        model.addAttribute("book", book);
        model.addAttribute("shelfBook", BookShelf.thumb(book.slug()));
        model.addAttribute("volumes", useVolumes ? volumes.stream()
                .map(v -> Map.of(
                        "label", msg(locale, "book.volumeNumber", LocaleDigits.in(locale, v)),
                        "number", LocaleDigits.in(locale, v),
                        // Bare, like every other url handed to a template: book.html adds
                        // the language with ${arPrefix}. This one carried the prefix as
                        // well, so every volume card on an Arabic book page pointed at
                        // /ar/ar/books/..., which resolves to nothing. The parts beside
                        // them were already bare, which is why only the volumes broke.
                        "url", "/books/" + bookSlug + "/volume/" + encode(v),
                        "chapterCount", book.chaptersInVolume(v).size()))
                .toList() : List.of());
        model.addAttribute("parts", useParts ? parts : List.of());
        model.addAttribute("chapters", useVolumes || useParts ? List.of() : book.chapters());
        model.addAttribute("blurb", blurbs.forSlug(bookSlug, locale.isArabic()));
        model.addAttribute("bookSummary", blurbs.summaryForSlug(bookSlug, locale.isArabic()));
        String bookName = named(locale, book.name(), book.nameAr());
        model.addAttribute("bookTitle", bookName);
        model.addAttribute("seoTitle", msg(locale, "seo.book.title", bookName));
        model.addAttribute("seoDescription", msg(locale, "seo.book.description",
                bookName, count(locale, book.count()), count(locale, book.chapters().size())));
        locale.applyTo(model, "/books/" + bookSlug);
        model.addAttribute("shareImageUrl", BASE_URL + "/books/" + bookSlug + "/card.png");
        model.addAttribute("jsonLd", bookJsonLd(book));
        LinkedHashMap<String, String> trail = new LinkedHashMap<>();
        trail.put(bookName, "/books/" + bookSlug);
        addBreadcrumbs(model, trail, locale);
        return "book";
    }

    @GetMapping("/books/{bookSlug}/volume/{volume}")
    public String volumePage(@PathVariable String bookSlug, @PathVariable String volume,
                             Model model, HttpServletResponse response,
                             HttpServletRequest request) throws IOException {
        Optional<BookCatalog.Book> found = catalog.book(bookSlug);
        if (found.isEmpty()) {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return null;
        }
        BookCatalog.Book book = found.get();
        List<BookCatalog.Chapter> chapters = book.chaptersInVolume(volume);
        if (chapters.isEmpty()) {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return null;
        }
        String label = "Volume " + volume;
        long narrations = chapters.stream().mapToLong(BookCatalog.Chapter::count).sum();
        List<BookCatalog.Part> parts = book.partsInVolume(volume);
        // As on the book page: volume 1 of Uyun akhbar al-Rida splits into "Content" and a
        // one-chapter "Introduction", which divides nothing.
        boolean useParts = !book.pagePartsIn(volume).isEmpty();

        model.addAttribute("book", book);
        model.addAttribute("shelfBook", BookShelf.thumb(book.slug()));
        model.addAttribute("volumeLabel", label);
        model.addAttribute("parts", useParts ? parts : List.of());
        model.addAttribute("chapters", useParts ? List.of() : chapters);
        model.addAttribute("volumes", List.of());
        model.addAttribute("narrationCount", narrations);
        // The real chapter count, not #lists.size(chapters). When a volume splits into
        // parts the chapter list is handed to the part pages instead, so the hero counted
        // an empty list and announced "0 chapters" on a volume holding 1,448 narrations —
        // seven of Al-Kafi's eight volume pages read that way, while the meta description
        // built from chapters.size() gave the true figure on the very same page.
        model.addAttribute("chapterCount", chapters.size());
        PageLocale locale = PageLocale.of(request);
        String bookName = named(locale, book.name(), book.nameAr());
        String volumeLabel = locale.isArabic()
                ? msg(locale, "book.volumeNumber", LocaleDigits.in(locale, volume)) : label;
        model.addAttribute("bookTitle", bookName);
        model.addAttribute("volumeLabel", volumeLabel);
        model.addAttribute("seoTitle", msg(locale, "seo.volume.title", bookName, volumeLabel));
        model.addAttribute("seoDescription", msg(locale, "seo.volume.description",
                bookName, volumeLabel, count(locale, narrations), count(locale, chapters.size())));
        locale.applyTo(model, "/books/" + bookSlug + "/volume/" + encode(volume));
        model.addAttribute("sectionSummary",
                blurbs.sectionSummaryForPath("books/" + bookSlug + "/volume/" + volume, locale.isArabic()));
        model.addAttribute("shareImageUrl", BASE_URL + "/books/" + bookSlug + "/volume/" + encode(volume) + "/card.png");

        LinkedHashMap<String, String> trail = new LinkedHashMap<>();
        trail.put(bookName, "/books/" + bookSlug);
        trail.put(volumeLabel, "/books/" + bookSlug + "/volume/" + encode(volume));
        addBreadcrumbs(model, trail, locale);
        model.addAttribute("jsonLd", bookJsonLd(book));
        return "volume";
    }

    @GetMapping("/books/{bookSlug}/part/{partSlug}")
    public String partPage(@PathVariable String bookSlug, @PathVariable String partSlug,
                           Model model, HttpServletResponse response,
                           HttpServletRequest request) throws IOException {
        Optional<BookCatalog.Book> foundBook = catalog.book(bookSlug);
        Optional<BookCatalog.Part> foundPart = catalog.part(bookSlug, partSlug);
        if (foundBook.isEmpty() || foundPart.isEmpty()) {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return null;
        }
        BookCatalog.Book book = foundBook.get();
        BookCatalog.Part part = foundPart.get();
        List<BookCatalog.Chapter> chapters = book.chaptersInPart(part.volume(), part.title());
        long narrations = chapters.stream().mapToLong(BookCatalog.Chapter::count).sum();

        model.addAttribute("book", book);
        model.addAttribute("shelfBook", BookShelf.thumb(book.slug()));
        // The part page reuses the volume template, whose heading is volumeLabel.
        PageLocale locale = PageLocale.of(request);
        String partTitle = named(locale, part.title(), part.titleAr());
        model.addAttribute("volumeLabel", partTitle);
        model.addAttribute("parts", List.of());
        model.addAttribute("chapters", chapters);
        model.addAttribute("volumes", List.of());
        model.addAttribute("narrationCount", narrations);
        // A part always lists its own chapters, so this equals #lists.size(chapters) here.
        // It is set anyway because volume.html is shared with volumePage, where the two
        // genuinely differ; a template reading one attribute on one route and another on
        // the other is how the "0 chapters" bug survived as long as it did.
        model.addAttribute("chapterCount", chapters.size());
        String bookName = named(locale, book.name(), book.nameAr());
        model.addAttribute("bookTitle", bookName);
        model.addAttribute("partTitle", partTitle);
        model.addAttribute("seoTitle", msg(locale, "seo.part.title", partTitle, bookName));
        model.addAttribute("seoDescription", msg(locale, "seo.part.description",
                bookName, partTitle, count(locale, narrations), count(locale, chapters.size())));

        // A part is a page of its own only when it is one of several parts that divide its
        // parent. A part wrapping one chapter *is* that chapter: same title, same narration
        // count, and the page's whole body is a single link to it. A part that is the only
        // one dividing its parent *is* that parent. Invariants 13 and 14.
        //
        // It points at the chapter's own canonical rather than at the chapter URL, because
        // a chapter holding one narration has already folded into that narration and a
        // part -> chapter -> narration chain is a signal Google follows but discounts.
        // Gated on the catalog's predicate, the one booksSitemap excludes by, and checked
        // against the chapters the page actually loaded: if the index and the catalog
        // briefly disagree the part stays self-canonical and merely unlisted, which is the
        // harmless way round.
        String canonicalPath = part.url();
        if (part.holdsSingleChapter()) {
            if (chapters.size() == 1) {
                // The one live lookup on this page. Everything else comes from the catalog's
                // snapshot, which survives an index outage on purpose; a canonical hint is
                // not worth a 500, so a failed lookup leaves the part self-canonical.
                try {
                    canonicalPath = canonicalPathFor(chapters.get(0), narrationsIn(chapters.get(0), locale));
                } catch (IOException | RuntimeException e) {
                    LOGGER.warn("Could not resolve the canonical for part '{}' of {}: {}",
                            partTitle, bookName, e.toString());
                }
            }
        } else if (!book.partIsItsOwnPage(part)) {
            // The only part dividing its parent covers the parent whole, so the parent is
            // the page: the hub lists those chapters itself now, and this URL says the same
            // thing one hop further down.
            canonicalPath = parentPathOf(bookSlug, book, part);
        }
        // The pair and the toggle describe *this* page, so they are built from the part's
        // own URL; the canonical then points wherever the fold sends it. Both have to carry
        // the language: an Arabic page whose canonical names the English URL is telling a
        // crawler the Arabic one should not be indexed at all.
        locale.applyTo(model, part.url());
        model.addAttribute("shareImageUrl", BASE_URL + part.url() + "/card.png");
        model.addAttribute("canonicalUrl", locale.urlFor(canonicalPath));
        model.addAttribute("sectionSummary", blurbs.sectionSummaryForPath(part.url(), locale.isArabic()));
        model.addAttribute("jsonLd", bookJsonLd(book));

        LinkedHashMap<String, String> trail = new LinkedHashMap<>();
        trail.put(bookName, "/books/" + bookSlug);
        if (part.volume() != null && !part.volume().isBlank() && book.volumes().size() > 1) {
            trail.put(msg(locale, "book.volumeNumber", LocaleDigits.in(locale, part.volume())),
                    "/books/" + bookSlug + "/volume/" + encode(part.volume()));
        }
        trail.put(partTitle, part.url());
        addBreadcrumbs(model, trail, locale);
        return "volume";
    }

    @GetMapping("/books/{bookSlug}/{chapterSlug}")
    public String chapterPage(@PathVariable String bookSlug, @PathVariable String chapterSlug,
                              @RequestParam(value = "tag", required = false) String tag,
                              Model model, HttpServletResponse response,
                              HttpServletRequest request) throws IOException {
        Optional<BookCatalog.Chapter> found = catalog.chapter(bookSlug, chapterSlug);
        if (found.isEmpty()) {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return null;
        }
        BookCatalog.Chapter chapter = found.get();
        // Resolved first: the narrations, their tags and the facet bar are all named
        // in this language, and the tags were still being named in English here.
        PageLocale locale = PageLocale.of(request);
        List<Map<String, Object>> all = narrationsIn(chapter, locale);

        // The chapter's filters (issue #170): topic and narrator, the search page's panel.
        // The page already holds every narration in the chapter, so the filtering is done
        // in the reader's browser by chapter-filter.js, over data-* the cards carry. A pick
        // is a button, not a link: no click makes a URL, and a crawler has nothing new to
        // walk. The old ?tag= links each re-rendered the chapter on the server, some 19,600
        // URLs of them, the pattern the November crawler fleet fed on.
        List<Map<String, Object>> narrations = all;
        List<Map<String, Object>> facets = tagFacets(all, null, chapter, locale);
        model.addAttribute("tagFacets", facets);
        model.addAttribute("narratorFacets", narratorFacets(all, locale));
        // A ?tag= URL still answers - card tag pills and bookmarks carry it - with the whole
        // chapter and that topic picked. Only a topic the chapter holds is picked.
        String askedTag = tag == null || tag.isBlank() ? null : tag.trim();
        String activeTag = askedTag != null
                && facets.stream().anyMatch(f -> askedTag.equals(f.get("slug"))) ? askedTag : null;
        model.addAttribute("activeTag", activeTag);
        // A filtered view is a slice of a page that is already indexed, so it points its
        // canonical back at the whole chapter rather than competing with it.
        model.addAttribute("robotsDirective", askedTag == null ? null : "noindex, follow");

        model.addAttribute("chapter", chapter);
        model.addAttribute("shelfBook", BookShelf.thumb(bookSlug));
        model.addAttribute("narrations", narrations);
        model.addAttribute("bookUrl", locale.prefix() + "/books/" + bookSlug);
        // The hero chips navigate where a destination exists: the book name and the
        // volume have pages, the section does not.
        model.addAttribute("volumeUrl", chapter.volume() == null || chapter.volume().isBlank()
                ? null : locale.prefix() + "/books/" + bookSlug + "/volume/" + encode(chapter.volume()));
        String chapterTitle = named(locale, chapter.title(), chapter.titleAr());
        String chapterBook = named(locale, chapter.bookName(), chapter.bookNameAr());
        model.addAttribute("chapterTitle", chapterTitle);
        model.addAttribute("bookTitle", chapterBook);
        model.addAttribute("seoTitle", msg(locale, "seo.chapter.title", chapterTitle, chapterBook));
        model.addAttribute("seoDescription", msg(locale, "seo.chapter.description",
                chapterTitle, count(locale, chapter.count()), chapterBook));
        // A chapter holding a single narration *is* that narration: the two pages carry
        // the same text, both were self-canonical, and both sat in a sitemap, so roughly
        // 4,000 pairs competed with each other and Search Console reported the whole
        // corpus as "Discovered - currently not indexed". The narration wins the pair: it
        // is the URL the MCP server cites, the share card names, and other narrations
        // link to. The chapter page stays crawlable and followed, so the hub graph of
        // invariant 5 is untouched — only the duplicate signal goes away.
        //
        // Gated on the catalog's predicate, the one booksSitemap excludes by, so no chapter
        // can be both listed in the sitemap and canonical to somewhere else. The size check
        // confirms the page really shows that one narration: if the index and the catalog
        // briefly disagree, the chapter stays self-canonical and merely unlisted, which is
        // the harmless way round.
        // master extracted this fold into canonicalPathFor; applyTo carries it into the
        // reader's language along with the hreflang pair.
        locale.applyTo(model, canonicalPathFor(chapter, all));
        model.addAttribute("shareImageUrl", BASE_URL + chapter.url() + "/card.png");
        model.addAttribute("jsonLd", chapterJsonLd(chapter, narrations));

        LinkedHashMap<String, String> trail = new LinkedHashMap<>();
        trail.put(chapterBook, "/books/" + bookSlug);
        trail.put(chapterTitle, chapter.url());
        // Previous/next stay inside the language the reader is in, title and URL alike.
        catalog.siblingChapter(chapter, -1).ifPresent(prev -> {
            model.addAttribute("prevUrl", locale.prefix() + prev.url());
            model.addAttribute("prevLabel", named(locale, prev.title(), prev.titleAr()));
        });
        catalog.siblingChapter(chapter, 1).ifPresent(next -> {
            model.addAttribute("nextUrl", locale.prefix() + next.url());
            model.addAttribute("nextLabel", named(locale, next.title(), next.titleAr()));
        });

        addBreadcrumbs(model, trail, locale);
        return "chapter";
    }

    /**
     * The hub a part hangs from: its volume when the book has more than one, else the book.
     *
     * <p>The same choice the breadcrumb trail makes, so a part that folds into its parent
     * folds into the page the trail says it came from.
     */
    private String parentPathOf(String bookSlug, BookCatalog.Book book, BookCatalog.Part part) {
        return part.volume() != null && !part.volume().isBlank() && book.volumes().size() > 1
                ? "/books/" + bookSlug + "/volume/" + encode(part.volume())
                : "/books/" + bookSlug;
    }

    /**
     * Where a chapter's page declares its canonical: itself, or the narration it folds
     * into when it holds exactly one.
     *
     * <p>Shared with {@code partPage} so a part wrapping that chapter lands on the same
     * URL the chapter does instead of on a URL that is itself non-canonical. The size
     * check confirms the page really loaded that one narration, so a momentary
     * disagreement between the index and the catalog leaves the page self-canonical
     * rather than pointing somewhere wrong.
     */
    /**
     * The path a chapter canonicalises to, in neither language.
     *
     * <p>Returned bare, because the caller adds the language. Its two arms did not agree
     * about that: chapter.url() is a bare path, while a card's url has carried the /ar
     * prefix since the cards learned to link within the reader's language — so an Arabic
     * page whose chapter folds into its single narration published a canonical of
     * /ar/ar/hadith/..., which resolves to nothing.
     */
    static String canonicalPathFor(BookCatalog.Chapter chapter, List<Map<String, Object>> narrations) {
        String path = chapter.holdsSingleNarration() && narrations.size() == 1
                ? str(narrations.get(0).get("url")) : chapter.url();
        return PageLocale.stripArabicPrefix(path);
    }

    /**
     * The narrations of one chapter, in the book's own numbering order.
     *
     * <p>Filtered on the same tuple the catalog is keyed by — a chapter title alone is
     * not unique, the same title recurs across volumes of the same book.
     */
    /**
     * What a narration card needs, in both languages.
     *
     * <p>Built rather than listed so the Arabic twin of a field cannot be forgotten when
     * a field is added.
     */
    private static final List<String> CARD_FIELDS = buildCardFields();

    private static List<String> buildCardFields() {
        List<String> translated = List.of("book", "part", "section", "chapter", "source",
                "edition", "publisher", "notes");
        List<String> fields = new ArrayList<>(List.of(
                "number", "english", "arabic", "volume", "topic_tags", "llm_similar", "kind",
                // chain_links / chain_links_en are the spans that turn the names inside the
                // printed isnad into links. Without them the card still draws its RIJAL
                // panel from chain_people, so the omission read as "the panel works, the
                // chain is plain text" rather than as a missing field.
                "chain_people", "chain_links", "chain_links_en"));
        for (String field : translated) {
            fields.add(field);
            fields.add(field + "_ar");
        }
        return List.copyOf(fields);
    }

    private List<Map<String, Object>> narrationsIn(BookCatalog.Chapter chapter, PageLocale locale)
            throws IOException {
        List<Map<String, Object>> results = new ArrayList<>();
        try (ESClientProvider provider = new ESClientProvider()) {
            ElasticsearchClient client = provider.client();
            SearchResponse<Map> response = client.search(s -> s
                    .index(ESClientProvider.INDEX)
                    .size(MAX_CHAPTER_NARRATIONS)
                    .trackTotalHits(t -> t.enabled(false))
                    // The _ar twins travel with their fields. Leaving them out is what
                    // made an Arabic chapter page cite "Al-Kāfi" and "The Book on Virtue
                    // of Knowledge": the card asks for the Arabic reading and falls back
                    // to the English when there is none, and a field that was never
                    // fetched looks exactly like a field with no translation.
                    .source(src -> src.filter(f -> f.includes(CARD_FIELDS)))
                    .query(q -> q.bool(b -> {
                        b.filter(f -> f.term(t -> t.field("book").value(chapter.bookName())));
                        b.filter(f -> f.term(t -> t.field("chapter.keyword").value(chapter.title())));
                        addFacetFilter(b, "volume", chapter.volume());
                        addFacetFilter(b, "part", chapter.part());
                        addFacetFilter(b, "section", chapter.section());
                        return b;
                    })), Map.class);

            for (Hit<Map> hit : response.hits().hits()) {
                @SuppressWarnings("unchecked")
                Map<String, Object> source = hit.source();
                if (source == null) {
                    continue;
                }
                Map<String, Object> card = cards.build(hit.id(), source, chapter.url(), BASE_URL, locale);
                List<String> narratorIds = narratorIdsIn(source.get("chain_links"));
                card.put("filterNarratorIds", narratorIds);
                card.put("filterNarrators", String.join(" ", narratorIds));
                card.put("filterTags", String.join(" ", slugsOf(card)));
                results.add(card);
            }
        }
        results.sort((a, b) -> compareNumbers(str(a.get("number")), str(b.get("number"))));

        // One query for the whole page: the TAFSIR rail carries a count like RELATED does.
        Map<String, Integer> counts = quranicInsights.insightCounts(
                results.stream().map(r -> str(r.get("id"))).toList());
        results.forEach(r -> r.put("quranCount", counts.getOrDefault(str(r.get("id")), 0)));
        return results;
    }

    private static void addFacetFilter(co.elastic.clients.elasticsearch._types.query_dsl.BoolQuery.Builder b,
                                       String field, String value) {
        if (value == null || value.isBlank()) {
            // A missing facet is a real distinction: "no volume" must not match every
            // volume, or a chapter page would list the whole book.
            b.mustNot(m -> m.exists(e -> e.field(field)));
            return;
        }
        b.filter(f -> f.term(t -> t.field(field).value(value)));
    }

    /** Sorts hadith 2 before hadith 10, falling back to text order for non-numeric labels. */
    static int compareNumbers(String a, String b) {
        try {
            return Long.compare(Long.parseLong(a.trim()), Long.parseLong(b.trim()));
        } catch (NumberFormatException e) {
            return a.compareTo(b);
        }
    }

    /** Volume labels are free text in the index, so they cannot go into a path raw. */
    private static String encode(String segment) {
        return URLEncoder.encode(segment, StandardCharsets.UTF_8).replace("+", "%20");
    }

    /**
     * The narration itself, with the chain of transmission stripped.
     *
     * <p>Excerpting the raw English would open every entry with its isnad — "A number of
     * our people have narrated from…" — which is near-identical boilerplate across
     * thousands of narrations, and would make every chapter page look like a page of
     * duplicates to a reader and to a crawler alike.
     */
    private static String matn(Map<String, Object> source) {
        Map<String, Object> segmented = new LinkedHashMap<>();
        segmented.put("english", source.get("english"));
        segmented.put("arabic", source.get("arabic"));
        try {
            HadithDisplaySegmenter.enrich(segmented);
        } catch (Exception e) {
            LOGGER.debug("Could not segment a narration for its excerpt", e);
        }
        String content = str(segmented.getOrDefault("englishContent", ""));
        return content.isBlank() ? str(source.get("english")) : content;
    }


    /** Topic tags present in this chapter, with counts, most common first. */
    private List<Map<String, Object>> tagFacets(List<Map<String, Object>> narrations,
                                                String activeTag, BookCatalog.Chapter chapter,
                                                PageLocale locale) {
        Map<String, Long> counts = new LinkedHashMap<>();
        for (Map<String, Object> narration : narrations) {
            for (String slug : slugsOf(narration)) {
                counts.merge(slug, 1L, Long::sum);
            }
        }
        return counts.entrySet().stream()
                .sorted((a, b) -> Long.compare(b.getValue(), a.getValue()))
                .map(e -> Map.<String, Object>of(
                        "slug", e.getKey(),
                        "label", topicLabels.label(e.getKey(), locale),
                        "count", e.getValue()))
                .toList();
    }

    /**
     * The chapter's narrators, most frequent first, each with the number of its narrations
     * whose chain names him. Counted from {@code chain_links} like the search page's narrator
     * filter, so the two agree; Imams are left out there and here (decision D6), and so is
     * anyone with no narrator page. Empty when the kill switch is off.
     */
    private List<Map<String, Object>> narratorFacets(List<Map<String, Object>> narrations,
                                                     PageLocale locale) {
        if (!searchFacets.enabled()) {
            return List.of();
        }
        Map<String, Long> counts = new HashMap<>();
        for (Map<String, Object> narration : narrations) {
            for (String id : narratorIdsOf(narration)) {
                counts.merge(id, 1L, Long::sum);
            }
        }
        Map<String, Long> ordered = new LinkedHashMap<>();
        counts.entrySet().stream()
                .sorted(Map.Entry.<String, Long>comparingByValue().reversed()
                        .thenComparing(Map.Entry.comparingByKey()))
                .forEach(e -> ordered.put(e.getKey(), e.getValue()));
        List<Map<String, Object>> facets = new ArrayList<>();
        for (Map<String, Object> facet : searchFacets.narratorFacets(ordered)) {
            String ar = str(facet.get("display_ar"));
            String en = str(facet.get("display_en"));
            String label = locale.isArabic() ? (ar.isBlank() ? en : ar) : (en.isBlank() ? ar : en);
            if (label.isBlank()) {
                continue;
            }
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("id", facet.get("id"));
            row.put("label", label);
            row.put("count", facet.get("count"));
            facets.add(row);
        }
        return facets;
    }

    @SuppressWarnings("unchecked")
    private static List<String> narratorIdsOf(Map<String, Object> narration) {
        Object raw = narration.get("filterNarratorIds");
        return raw instanceof List<?> list ? (List<String>) list : List.of();
    }

    /** The narrators a narration's printed chain is linked to: {@code n…} ids, once each. */
    static List<String> narratorIdsIn(Object chainLinks) {
        if (!(chainLinks instanceof List<?> links)) {
            return List.of();
        }
        java.util.LinkedHashSet<String> ids = new java.util.LinkedHashSet<>();
        for (Object link : links) {
            if (link instanceof Map<?, ?> map && map.get("p") instanceof String id
                    && NARRATOR_ID.matcher(id).matches()) {
                ids.add(id);
            }
        }
        return List.copyOf(ids);
    }

    private static final java.util.regex.Pattern NARRATOR_ID = java.util.regex.Pattern.compile("n[0-9]{6}");

    @SuppressWarnings("unchecked")
    private static List<String> slugsOf(Map<String, Object> narration) {
        Object raw = narration.get("tagSlugs");
        return raw instanceof List<?> list ? (List<String>) list : List.of();
    }









    private static String str(Object value) {
        return value == null ? "" : value.toString();
    }

    private static String excerpt(String html) {
        String text = html.replaceAll("<[^>]*>", " ").replaceAll("\\s+", " ").trim();
        if (text.length() <= EXCERPT_CHARS) {
            return text;
        }
        int cut = text.lastIndexOf(' ', EXCERPT_CHARS);
        return text.substring(0, cut <= 0 ? EXCERPT_CHARS : cut) + "…";
    }

    /** A message in the page's language. Arguments are pre-formatted strings. */
    private String msg(PageLocale locale, String key, Object... args) {
        return messages.getMessage(key, args, locale.locale());
    }

    /** The Arabic name when there is one and the page is Arabic; the English one otherwise. */
    private static String named(PageLocale locale, String english, String arabic) {
        return locale.isArabic() && arabic != null && !arabic.isBlank() ? arabic : english;
    }

    /** Thousands-separated, in Latin digits, because these land in titles a crawler reads. */
    /**
     * A number written in the digits the page is set in.
     *
     * <p>The templates format their counts through Thymeleaf, which already follows the
     * locale, so an Arabic page showed its chapter count as ١٨٩ while the meta
     * description built here read 189 for the same page. The mismatch is visible in the
     * one place it matters most, the search result.
     */
    private static String count(PageLocale locale, long value) {
        return NumberFormat.getIntegerInstance(locale.locale()).format(value);
    }

    /**
     * The visible breadcrumb trail and its BreadcrumbList, built from one list so the two
     * can never disagree — a mismatch between them is exactly what Google flags.
     */
    private void addBreadcrumbs(Model model, Map<String, String> trail, PageLocale locale) {
        List<Map<String, String>> crumbs = new ArrayList<>();
        // Every URL in the trail carries the prefix, so a reader following it back up
        // stays in Arabic, and the BreadcrumbList describes the page it is actually on.
        String prefix = locale.prefix();
        crumbs.add(Map.of("name", msg(locale, "crumb.home"), "url", prefix + "/"));
        crumbs.add(Map.of("name", msg(locale, "nav.books"), "url", prefix + "/books"));
        trail.forEach((name, url) -> crumbs.add(Map.of("name", name, "url", prefix + url)));
        model.addAttribute("breadcrumbs", crumbs);
        model.addAttribute("breadcrumbJsonLd", StructuredData.breadcrumbs(crumbs));
    }

    private String booksIndexJsonLd(List<BookCatalog.Book> books) {
        List<Map<String, Object>> items = new ArrayList<>();
        int position = 1;
        for (BookCatalog.Book book : books) {
            items.add(new LinkedHashMap<>(Map.of(
                    "@type", "ListItem",
                    "position", position++,
                    "name", book.name(),
                    "url", BASE_URL + "/books/" + book.slug())));
        }
        return write(new LinkedHashMap<>(Map.of(
                "@context", "https://schema.org",
                "@type", "ItemList",
                "name", "Shia hadith collections",
                "numberOfItems", books.size(),
                "itemListElement", items)));
    }

    private String bookJsonLd(BookCatalog.Book book) {
        Map<String, Object> ld = new LinkedHashMap<>();
        ld.put("@context", "https://schema.org");
        ld.put("@type", "Book");
        ld.put("name", book.name());
        ld.put("url", BASE_URL + "/books/" + book.slug());
        ld.put("numberOfPages", book.count());
        ld.put("inLanguage", List.of("ar", "en"));
        ld.put("genre", "Hadith");
        return write(ld);
    }

    private String chapterJsonLd(BookCatalog.Chapter chapter, List<Map<String, Object>> narrations) {
        List<Map<String, Object>> items = new ArrayList<>();
        int position = 1;
        for (Map<String, Object> narration : narrations) {
            items.add(new LinkedHashMap<>(Map.of(
                    "@type", "ListItem",
                    "position", position++,
                    "url", BASE_URL + narration.get("url"))));
        }
        Map<String, Object> ld = new LinkedHashMap<>();
        ld.put("@context", "https://schema.org");
        ld.put("@type", "ItemList");
        ld.put("name", chapter.title());
        ld.put("numberOfItems", narrations.size());
        ld.put("itemListElement", items);
        return write(ld);
    }

    private String write(Object value) {
        try {
            return JSON.writerWithDefaultPrettyPrinter().writeValueAsString(value);
        } catch (Exception e) {
            LOGGER.warn("Could not serialise JSON-LD", e);
            return "{}";
        }
    }
}
