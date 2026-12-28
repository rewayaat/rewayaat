package com.rewayaat.controllers;

import com.rewayaat.service.Honorifics;
import com.rewayaat.service.LocaleDigits;
import com.rewayaat.service.NarratorDirectory;
import com.rewayaat.service.NarratorService;
import com.rewayaat.service.PageLocale;
import com.rewayaat.service.StructuredData;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.MessageSource;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.servlet.view.RedirectView;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

/**
 * The lists under /narrators: by letter, by rijal book, by Imam. Paths only, never a query, so
 * the pages a crawler can find are the few hundred that exist. See {@link NarratorDirectory}.
 */
@Controller
public class NarratorDirectoryController {

    private final NarratorDirectory directory;
    private final NarratorService narrators;
    private final Honorifics honorifics;
    private final LocaleDigits digits;
    private final MessageSource messages;

    public NarratorDirectoryController(NarratorDirectory directory, NarratorService narrators,
                                       Honorifics honorifics, LocaleDigits digits,
                                       MessageSource messages) {
        this.directory = directory;
        this.narrators = narrators;
        this.honorifics = honorifics;
        this.digits = digits;
        this.messages = messages;
    }

    /** English only: the Latin alphabet orders nothing on an Arabic page. */
    @GetMapping({"/narrators/letter/{letter:[a-z]}", "/narrators/letter/{letter:[a-z]}/{page:[0-9]{1,3}}"})
    public Object byLetter(@PathVariable("letter") String letter,
                           @PathVariable(value = "page", required = false) Integer page,
                           Model model, HttpServletRequest request) {
        String base = "/narrators/letter/" + letter;
        if (Objects.equals(page, 1)) {
            return first(PageLocale.ENGLISH, base);
        }
        Object view = list(directory.byLetter(letter, page == null ? 1 : page), base, "letter",
                letter.toUpperCase(java.util.Locale.ROOT), PageLocale.ENGLISH, model);
        model.addAttribute("hreflangAlternates", null);
        model.addAttribute("switchLocalePath", PageLocale.ARABIC.prefix() + "/narrators");
        return view;
    }

    @GetMapping({"/narrators/book/{book:[a-z]+}", "/narrators/book/{book:[a-z]+}/{page:[0-9]{1,3}}"})
    public Object byBook(@PathVariable("book") String book,
                         @PathVariable(value = "page", required = false) Integer page,
                         Model model, HttpServletRequest request) {
        PageLocale locale = PageLocale.of(request);
        String base = "/narrators/book/" + book;
        if (!NarratorDirectory.BOOKS.contains(book)) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        if (Objects.equals(page, 1)) {
            return first(locale, base);
        }
        model.addAttribute("about", msg(locale, "rijal.book." + book + ".author") + ". "
                + msg(locale, "rijal.book." + book + ".about"));
        return list(directory.byBook(book, page == null ? 1 : page, locale.isArabic()), base, "book",
                msg(locale, "rijal.book." + book + ".title"), locale, model);
    }

    @GetMapping({"/narrators/imam/{imam:[0-9]{1,2}}", "/narrators/imam/{imam:[0-9]{1,2}}/{page:[0-9]{1,3}}"})
    public Object byImam(@PathVariable("imam") int imam,
                         @PathVariable(value = "page", required = false) Integer page,
                         Model model, HttpServletRequest request) {
        PageLocale locale = PageLocale.of(request);
        if (imam > NarratorDirectory.LAST_IMAM) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        String base = "/narrators/imam/" + imam;
        if (Objects.equals(page, 1)) {
            return first(locale, base);
        }
        return list(directory.byImam(imam, page == null ? 1 : page, locale.isArabic()), base, "imam",
                imamName(imam, locale), locale, model);
    }

    private Object list(NarratorDirectory.Page men, String base, String kind, String of,
                        PageLocale locale, Model model) {
        if (men == null) {
            // An empty directory is a failed read, not an answer: a 404 would have a crawler
            // drop pages that are only out of reach for a minute.
            throw new ResponseStatusException(directory.books().isEmpty()
                    ? HttpStatus.SERVICE_UNAVAILABLE : HttpStatus.NOT_FOUND);
        }
        String path = men.number() == 1 ? base : base + "/" + men.number();
        locale.applyTo(model, path);
        String heading = msg(locale, "narrators.by." + kind + ".heading", of);
        String title = msg(locale, "seo.narrators.by." + kind + ".title", of);
        if (men.pages() > 1) {
            String where = msg(locale, "narrators.by.page", digits.of(men.number()), digits.of(men.pages()));
            title += " (" + where + ")";
            model.addAttribute("where", where);
        }
        model.addAttribute("navCurrent", "narrators");
        model.addAttribute("heading", heading);
        model.addAttribute("lead", msg(locale, "narrators.by." + kind + ".lead", of,
                digits.grouped(men.total())));
        model.addAttribute("men", men.rows());
        model.addAttribute("seoTitle", title);
        model.addAttribute("seoDescription", msg(locale, "seo.narrators.by." + kind + ".description", of,
                digits.grouped(men.total())));
        model.addAttribute("prevUrl", men.number() == 1 ? null
                : locale.prefix() + base + (men.number() == 2 ? "" : "/" + (men.number() - 1)));
        model.addAttribute("nextUrl", men.number() == men.pages() ? null
                : locale.prefix() + base + "/" + (men.number() + 1));
        List<Map<String, String>> pages = new java.util.ArrayList<>();
        for (int i = 1; men.pages() > 1 && i <= men.pages(); i++) {
            Map<String, String> link = new LinkedHashMap<>();
            link.put("label", String.valueOf(digits.of(i)));
            link.put("url", i == men.number() ? "" : locale.prefix() + base + (i == 1 ? "" : "/" + i));
            pages.add(link);
        }
        model.addAttribute("pages", pages);
        List<Map<String, String>> crumbs = List.of(
                Map.of("name", msg(locale, "crumb.home"), "url", locale.prefix() + "/"),
                Map.of("name", msg(locale, "crumb.narrators"), "url", locale.prefix() + "/narrators"),
                Map.of("name", heading, "url", locale.prefix() + path));
        model.addAttribute("breadcrumbs", crumbs);
        model.addAttribute("breadcrumbJsonLd", StructuredData.breadcrumbs(crumbs));
        Map<String, Object> ld = new LinkedHashMap<>();
        ld.put("@context", "https://schema.org");
        ld.put("@type", "CollectionPage");
        ld.put("name", title);
        ld.put("url", locale.urlFor(path));
        model.addAttribute("jsonLd", StructuredData.write(ld));
        return "narrator-directory";
    }

    /** The name his own page carries, with what is said after it. */
    String imamName(int imam, PageLocale locale) {
        String id = String.format("i%02d", imam);
        Map<String, Object> man = narrators.getNarrator(id);
        Object name = man == null ? null : man.get(locale.isArabic() ? "display_ar" : "display_en");
        if (name == null) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE);
        }
        return honorifics.titled(name, id, locale.isArabic());
    }

    /** Page one has one address. */
    private static RedirectView first(PageLocale locale, String base) {
        RedirectView moved = new RedirectView(locale.prefix() + base);
        moved.setStatusCode(HttpStatus.MOVED_PERMANENTLY);
        return moved;
    }

    private String msg(PageLocale locale, String key, Object... args) {
        return messages.getMessage(key, args, locale.locale());
    }
}
