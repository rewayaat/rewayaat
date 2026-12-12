package com.rewayaat.controllers;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import io.swagger.v3.oas.annotations.Hidden;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.servlet.View;
import org.springframework.web.util.UriComponentsBuilder;

import java.util.List;
import java.util.Optional;

import com.rewayaat.service.BookCatalog;
import com.rewayaat.service.BookShelf;

import com.rewayaat.service.PageLocale;
import jakarta.servlet.http.HttpServletRequest;

/**
 * Handles requests for the home page.
 */
@Hidden
@Controller
@RequestMapping(value = "/")
public class HomeController {

    private static final Logger log = LoggerFactory.getLogger(HomeController.class);

    /** The home page shows twelve of them, three rows of four at full width. */
    private static final int PROMINENT = 12;

    private final BookCatalog catalog;
    private final org.springframework.context.MessageSource messages;
    private final LegacyIdRedirects legacyIds;
    private final com.rewayaat.service.ProminentNarrators prominent;

    public HomeController(BookCatalog catalog,
                          org.springframework.context.MessageSource messages,
                          LegacyIdRedirects legacyIds,
                          com.rewayaat.service.ProminentNarrators prominent) {
        this.messages = messages;
        this.catalog = catalog;
        this.legacyIds = legacyIds;
        this.prominent = prominent;
    }

    /**
     * The host every canonical points at. The app also answers on rewayaat.info, and the
     * home page previously carried a relative {@code <link rel="canonical" href="/">},
     * which resolves against whichever host served it — so the mirror declared itself
     * canonical and the two domains competed for the same rankings.
     */
    static final String BASE_URL = com.rewayaat.service.PageLocale.BASE_URL;

    /**
     * Front-loaded with the phrase the site is trying to rank for. The old title opened
     * with "HDP", an acronym nobody searches, and never contained the word "Shia" at all —
     * neither did the description or the H1, so the only on-page use of the target phrase
     * was a {@code keywords} meta, which Google has ignored since 2009.
     */
    static final String HOME_TITLE =
            "Shia Hadith Database — Search 50,000+ Narrations in Arabic & English";

    static final String HOME_DESCRIPTION =
            "Search 50,000+ Shia hadith in Arabic and English. Browse Al-Kafi, Nahj al-Balagha, "
            + "Man La Yahduruh al-Faqih and more, with similar narrations and Quranic insights.";

    /**
     * Site-level structured data. {@code WebSite} with a {@code SearchAction} is what makes a
     * sitelinks search box eligible; {@code Organization} ties the site to the Academy for
     * Learning Islam as a publisher. The home page previously carried no JSON-LD at all.
     */
    private static final String HOME_JSON_LD = """
            [{
              "@context": "https://schema.org",
              "@type": "WebSite",
              "@id": "%1$s/#website",
              "url": "%1$s/",
              "name": "The Hadith Database",
              "alternateName": ["HDP", "HDP - The Hadith Database", "Shia Hadith Database"],
              "description": "%2$s",
              "inLanguage": ["en", "ar"],
              "publisher": { "@id": "%1$s/#organization" },
              "potentialAction": {
                "@type": "SearchAction",
                "target": {
                  "@type": "EntryPoint",
                  "urlTemplate": "%1$s/?q={search_term_string}"
                },
                "query-input": "required name=search_term_string"
              }
            },
            {
              "@context": "https://schema.org",
              "@type": ["Organization", "EducationalOrganization"],
              "@id": "%1$s/#organization",
              "name": "The Hadith Database",
              "url": "%1$s",
              "logo": "%1$s/img/mainlogo-transparent.png",
              "email": "rewayaat.org@gmail.com",
              "sameAs": ["https://github.com/rewayaat/rewayaat"]
            }]
            """.formatted(BASE_URL, HOME_DESCRIPTION);

    @RequestMapping(method = RequestMethod.GET)
    public final String home(@RequestParam(value = "q", required = false, defaultValue = "") String query,
                             @RequestParam(value = "page", defaultValue = "1") int page,
                             @RequestParam(value = "sort_fields", required = false) String sortFields,
                             @RequestParam(value = "topic_tags", required = false) List<String> topicTags,
                             @RequestParam(value = "book", required = false) List<String> bookPins,
                             @RequestParam(value = "narrator", required = false) List<String> narrators,
                             HttpServletRequest request, final Model model) {
        Optional<String> moved = legacyIds.target(query);
        if (moved.isPresent()) {
            // A permanent move: the old address is a bookmark or a crawler's memory of a
            // narration that now has its own page, and a 302 would keep it alive.
            if (request != null) {
                request.setAttribute(View.RESPONSE_STATUS_ATTRIBUTE, HttpStatus.MOVED_PERMANENTLY);
            }
            return "redirect:" + moved.get();
        }
        log.debug("Home request: query='{}', page={}, sort_fields='{}'", query, page, sortFields);
        model.addAttribute("query", query);
        model.addAttribute("page", page);
        model.addAttribute("sort_fields", sortFields);

        // The home page body used to be fetched over XHR, so the served HTML carried no
        // content and no links. It is rendered from the catalog now, which also gives the
        // page its first internal links into the book hubs.
        List<BookCatalog.Book> books = catalog.books();
        model.addAttribute("books", books);
        model.addAttribute("shelf", BookShelf.arrange(books));
        model.addAttribute("totalNarrations", books.stream().mapToLong(BookCatalog.Book::count).sum());

        // The constants stay: the JSON-LD above is the site's own description and is not
        // per-request. What a reader and a crawler see is the page's own language.
        PageLocale homeLocale = PageLocale.of(request);

        // The men the books lean on most, counted rather than chosen. This is the way into
        // the narrator pages from the home page: until now nothing above the chains linked
        // to them at all.
        model.addAttribute("prominentNarrators", prominent.top(PROMINENT, homeLocale));
        model.addAttribute("seoTitle",
                messages.getMessage("seo.home.title", null, homeLocale.locale()));
        model.addAttribute("seoDescription",
                messages.getMessage("seo.home.description", null, homeLocale.locale()));
        homeLocale.applyTo(model, "/");
        model.addAttribute("jsonLd", HOME_JSON_LD);

        // A search result page is thin, unbounded and duplicates the narration pages it
        // links to. The canonical already folds it into the home page; "noindex, follow"
        // makes that explicit while still letting crawlers walk through to the results.
        // The same holds for a filter alone: /?narrator=n000394 is the shell with a list
        // fetched into it, and the indexable pages for that list are the narrator's own page
        // and the book's. Not Disallowed in robots.txt: a blocked URL can still be indexed
        // from a link, because the crawler never sees the noindex (issue #170, D7). The
        // values are not validated here; the page is the same shell either way.
        boolean filtered = anyValue(topicTags) || anyValue(bookPins) || anyValue(narrators);
        model.addAttribute("robotsDirective", query.isBlank() && !filtered ? null : "noindex, follow");

        return "index";
    }

    private static boolean anyValue(List<String> values) {
        return values != null && values.stream().anyMatch(v -> v != null && !v.isBlank());
    }

    @RequestMapping(value = "/auth/verify", method = RequestMethod.GET)
    public String verifyRedirect(@RequestParam(value = "token", required = false, defaultValue = "") String token,
                                 HttpServletRequest request) {
        return redirectToSigninWithToken("verify_token", token, request);
    }

    @RequestMapping(value = "/auth/reset", method = RequestMethod.GET)
    public String resetRedirect(@RequestParam(value = "token", required = false, defaultValue = "") String token,
                                HttpServletRequest request) {
        return redirectToSigninWithToken("reset_token", token, request);
    }

    @RequestMapping(value = "/edit", method = RequestMethod.GET)
    public String editPage(@RequestParam(value = "id", required = false) String id,
                           @RequestParam(value = "returnTo", required = false) String returnTo,
                           Model model) {
        if (id != null && !id.isBlank()) {
            model.addAttribute("hadithId", id);
        }
        model.addAttribute("returnTo", safeReturnTo(returnTo));
        return "edit";
    }

    /**
     * The editor navigates to this value after a successful save, so anything that is
     * not a path on this site is an open redirect. Site-relative paths only: a leading
     * slash, but not a protocol-relative "//host" and not a "/\host" that some browsers
     * normalise the same way.
     */
    static String safeReturnTo(String returnTo) {
        if (returnTo == null || returnTo.isBlank() || returnTo.charAt(0) != '/') {
            return "/";
        }
        if (returnTo.length() > 1 && (returnTo.charAt(1) == '/' || returnTo.charAt(1) == '\\')) {
            return "/";
        }
        return returnTo;
    }

    private String redirectToSigninWithToken(String queryKey, String token,
                                             HttpServletRequest request) {
        // Keep the language across the redirect. Arriving from an Arabic mail at
        // /ar/auth/verify and being bounced to the English sign-in page is the same
        // trapdoor the link sweep exists to catch, just reached from outside the site.
        UriComponentsBuilder builder = UriComponentsBuilder.fromPath(
                PageLocale.of(request).prefix() + "/signin.html");
        if (token != null && !token.isBlank()) {
            builder.queryParam(queryKey, token);
        }
        return "redirect:" + builder.build().encode().toUriString();
    }
}
