package com.rewayaat.controllers;

import com.rewayaat.service.HadithCardFactory;
import com.rewayaat.service.LocaleDigits;
import com.rewayaat.service.PageLocale;
import com.rewayaat.service.QuranCatalog;
import com.rewayaat.service.QuranicInsightsService;
import com.rewayaat.service.VerseExploreService;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.context.MessageSource;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;

import java.io.IOException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * Explore by verse: the surahs, a surah's verses, and the narrations linked to one verse.
 *
 * <p>Unlisted for now. Nothing on the site links here, the pages are not in a sitemap, and
 * each answers {@code noindex, nofollow} (robots.txt disallows the tree as well), so they can
 * be read and judged before anyone is sent to them. Opening them up is removing those three.
 */
@Controller
public class VerseExplorePageController {

    private static final int PAGE_SIZE = 30;
    private static final String HIDDEN = "noindex, nofollow";

    private final QuranCatalog quran;
    private final VerseExploreService explore;
    private final HadithCardFactory cards;
    private final QuranicInsightsService insights;
    private final MessageSource messages;

    public VerseExplorePageController(QuranCatalog quran, VerseExploreService explore, HadithCardFactory cards,
                                      QuranicInsightsService insights, MessageSource messages) {
        this.quran = quran;
        this.explore = explore;
        this.cards = cards;
        this.insights = insights;
        this.messages = messages;
    }

    @GetMapping("/quran")
    public String index(Model model, HttpServletRequest request, HttpServletResponse response) throws IOException {
        PageLocale locale = PageLocale.of(request);
        List<QuranCatalog.Surah> surahs = quran.surahs();
        if (surahs.isEmpty()) {
            response.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            return null;
        }
        Map<Integer, VerseExploreService.SurahCount> counts = explore.surahCounts();
        List<Map<String, Object>> rows = new ArrayList<>();
        long verses = 0;
        for (QuranCatalog.Surah s : surahs) {
            VerseExploreService.SurahCount c = counts.get(s.number());
            Map<String, Object> row = surahRow(s, locale);
            row.put("narrations", c == null ? 0L : c.narrations());
            row.put("verses", c == null ? 0 : c.verses());
            verses += c == null ? 0 : c.verses();
            rows.add(row);
        }
        model.addAttribute("surahs", rows);
        model.addAttribute("linkedVerses", verses);
        common(model, locale, msg(locale, "quran.explore.title"), crumbs(locale));
        return "quran-index";
    }

    @GetMapping("/quran/{surah}")
    public String surah(@PathVariable String surah, @RequestParam(value = "page", defaultValue = "1") int page,
                        Model model, HttpServletRequest request, HttpServletResponse response) throws IOException {
        PageLocale locale = PageLocale.of(request);
        Optional<QuranCatalog.Surah> found = parse(surah).flatMap(quran::surah);
        if (found.isEmpty()) {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return null;
        }
        QuranCatalog.Surah s = found.get();
        Map<Integer, Long> counts = explore.verseCounts(s.number());
        List<Map<String, Object>> ayahs = new ArrayList<>();
        for (int a = 1; a <= s.ayahCount(); a++) {
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("ayah", a);
            row.put("label", LocaleDigits.in(locale, String.valueOf(a)));
            row.put("count", counts.getOrDefault(a, 0L));
            row.put("url", locale.prefix() + "/quran/" + s.number() + "/" + a);
            ayahs.add(row);
        }
        model.addAttribute("surah", surahRow(s, locale));
        model.addAttribute("ayahs", ayahs);
        model.addAttribute("linkedAyahs", counts.size());
        model.addAttribute("opening", quran.verses(List.of(s.number() + ":1")).get(s.number() + ":1"));
        addNarrations(model, explore.surahLinks(s.number()), page, locale,
                locale.prefix() + "/quran/" + s.number());
        String name = QuranCatalog.label(s, locale.isArabic());
        common(model, locale, msg(locale, "quran.explore.surahTitle", name), crumbs(locale, name, null));
        return "quran-surah";
    }

    @GetMapping("/quran/{surah}/{ayah}")
    public String verse(@PathVariable String surah, @PathVariable String ayah,
                        @RequestParam(value = "page", defaultValue = "1") int page,
                        Model model, HttpServletRequest request, HttpServletResponse response) throws IOException {
        PageLocale locale = PageLocale.of(request);
        Optional<String> key = quran.verseKey(surah + ":" + ayah);
        if (key.isEmpty()) {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return null;
        }
        String verseKey = key.get();
        QuranCatalog.Surah s = quran.surah(Integer.parseInt(verseKey.split(":")[0])).orElseThrow();
        int a = Integer.parseInt(verseKey.split(":")[1]);
        String name = QuranCatalog.label(s, locale.isArabic());
        String ref = name + " " + LocaleDigits.in(locale, verseKey);

        model.addAttribute("surah", surahRow(s, locale));
        model.addAttribute("verseKey", verseKey);
        model.addAttribute("verseRef", ref);
        model.addAttribute("ayahLabel", LocaleDigits.in(locale, String.valueOf(a)));
        model.addAttribute("verse", quran.verses(List.of(verseKey)).get(verseKey));
        model.addAttribute("prevUrl", a > 1 ? locale.prefix() + "/quran/" + s.number() + "/" + (a - 1) : null);
        model.addAttribute("nextUrl", a < s.ayahCount() ? locale.prefix() + "/quran/" + s.number() + "/" + (a + 1) : null);
        model.addAttribute("searchUrl", locale.prefix() + "/?verse=" + verseKey);
        // The address the verse card in a narration's text links to, built the same way.
        String slug = s.nameEn().toLowerCase(java.util.Locale.ROOT).replaceAll("[^a-z0-9]+", "-")
                .replaceAll("^-+|-+$", "");
        model.addAttribute("readUrl", "https://al-islam.org/quran/surah/" + s.number()
                + (slug.isEmpty() ? "" : "/" + slug) + "/ayat/" + a);
        addNarrations(model, explore.verseLinks(verseKey), page, locale,
                locale.prefix() + "/quran/" + s.number() + "/" + a);
        common(model, locale, ref, crumbs(locale, name, locale.prefix() + "/quran/" + s.number(), ref));
        return "quran-verse";
    }

    /**
     * One page of the linked narrations as the site's own cards, with a heading wherever the
     * kind of link changes, and the reason each one is linked.
     */
    private void addNarrations(Model model, List<VerseExploreService.Link> links, int page, PageLocale locale,
                               String base) {
        Map<String, Long> byKind = new LinkedHashMap<>();
        for (String kind : VerseExploreService.KIND_ORDER) {
            long n = links.stream().filter(l -> l.kind().equals(kind)).count();
            if (n > 0) {
                byKind.put(kind, n);
            }
        }
        List<Map<String, Object>> kinds = new ArrayList<>();
        byKind.forEach((kind, n) -> kinds.add(Map.of("kind", kind, "label", msg(locale, "quran.kind." + kind),
                "count", LocaleDigits.in(locale, String.valueOf(n)))));

        int pages = Math.max(1, (links.size() + PAGE_SIZE - 1) / PAGE_SIZE);
        int current = Math.min(Math.max(page, 1), pages);
        List<VerseExploreService.Link> slice = links.subList(Math.min((current - 1) * PAGE_SIZE, links.size()),
                Math.min(current * PAGE_SIZE, links.size()));
        Map<String, Map<String, Object>> docs = explore.narrations(
                slice.stream().map(VerseExploreService.Link::hadithId).toList(), HadithCardFactory.CARD_FIELDS);
        Map<String, Integer> quranCounts = insights.insightCounts(new ArrayList<>(docs.keySet()));

        List<Map<String, Object>> entries = new ArrayList<>();
        String lastKind = null;
        for (VerseExploreService.Link link : slice) {
            Map<String, Object> source = docs.get(link.hadithId());
            if (source == null) {
                continue;
            }
            Map<String, Object> card = cards.build(link.hadithId(), source, base, HomeController.BASE_URL, locale);
            card.put("quranCount", quranCounts.getOrDefault(link.hadithId(), 0));
            Map<String, Object> entry = new LinkedHashMap<>();
            entry.put("card", card);
            entry.put("kind", link.kind());
            entry.put("kindHeading", link.kind().equals(lastKind) ? null : msg(locale, "quran.kind." + link.kind()));
            String reason = locale.isArabic() && !link.reasonAr().isEmpty() ? link.reasonAr() : link.reason();
            entry.put("reason", reason.isEmpty() ? null : reason);
            entries.add(entry);
            lastKind = link.kind();
        }
        model.addAttribute("kinds", kinds);
        model.addAttribute("total", links.size());
        model.addAttribute("totalLabel", LocaleDigits.in(locale, String.valueOf(links.size())));
        model.addAttribute("entries", entries);
        model.addAttribute("page", current);
        model.addAttribute("pages", pages);
        model.addAttribute("pageLabel", msg(locale, "quran.explore.page",
                LocaleDigits.in(locale, String.valueOf(current)), LocaleDigits.in(locale, String.valueOf(pages))));
        model.addAttribute("prevPageUrl", current > 1 ? base + "?page=" + (current - 1) : null);
        model.addAttribute("nextPageUrl", current < pages ? base + "?page=" + (current + 1) : null);
    }

    private Map<String, Object> surahRow(QuranCatalog.Surah s, PageLocale locale) {
        Map<String, Object> row = new LinkedHashMap<>();
        row.put("number", s.number());
        row.put("numberLabel", LocaleDigits.in(locale, String.valueOf(s.number())));
        row.put("name", QuranCatalog.label(s, locale.isArabic()));
        row.put("other", QuranCatalog.label(s, !locale.isArabic()));
        row.put("nameAr", s.nameAr());
        row.put("meaning", s.meaning());
        row.put("ayahCount", s.ayahCount());
        row.put("ayahCountLabel", LocaleDigits.in(locale, String.valueOf(s.ayahCount())));
        row.put("url", locale.prefix() + "/quran/" + s.number());
        return row;
    }

    private void common(Model model, PageLocale locale, String title, List<Map<String, String>> crumbs) {
        model.addAttribute("htmlLang", locale.tag());
        model.addAttribute("htmlDir", locale.direction());
        model.addAttribute("isArabic", locale.isArabic());
        model.addAttribute("robotsDirective", HIDDEN);
        model.addAttribute("pageCss", "/css/verse-explore.css");
        // None of the header's sections is this one; without this it underlined Books.
        model.addAttribute("navCurrent", "quran");
        model.addAttribute("seoTitle", title + " — " + msg(locale, "site.name"));
        model.addAttribute("seoDescription", msg(locale, "quran.explore.description"));
        model.addAttribute("breadcrumbs", crumbs);
    }

    private List<Map<String, String>> crumbs(PageLocale locale, String... trail) {
        List<Map<String, String>> crumbs = new ArrayList<>();
        crumbs.add(Map.of("name", msg(locale, "crumb.home"), "url", locale.prefix() + "/"));
        crumbs.add(Map.of("name", msg(locale, "quran.explore.crumb"), "url", locale.prefix() + "/quran"));
        // name, url pairs; a null url is the page itself
        for (int i = 0; i < trail.length; i += 2) {
            String url = i + 1 < trail.length && trail[i + 1] != null ? trail[i + 1] : "";
            crumbs.add(Map.of("name", trail[i], "url", url));
        }
        return crumbs;
    }

    private static Optional<Integer> parse(String number) {
        try {
            return Optional.of(Integer.parseInt(number.trim()));
        } catch (NumberFormatException e) {
            return Optional.empty();
        }
    }

    private String msg(PageLocale locale, String key, Object... args) {
        return messages.getMessage(key, args, key, locale.locale());
    }
}
