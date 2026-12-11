package com.rewayaat.controllers;

import com.rewayaat.service.BookCatalog;
import java.util.List;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import com.rewayaat.service.PageLocale;
import org.springframework.context.support.ResourceBundleMessageSource;
import org.springframework.ui.ExtendedModelMap;
import org.springframework.ui.Model;
import org.springframework.http.HttpStatus;
import org.springframework.web.servlet.View;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class HomeControllerTest {

    /** The catalog is only read for the rendered book list; an empty one is enough here. */
    private static HomeController controller() {
        // The real bundle rather than a stub: the title and description assertions below
        // are then checking the strings the site actually serves.
        ResourceBundleMessageSource messages = new ResourceBundleMessageSource();
        messages.setBasename("messages");
        messages.setDefaultEncoding("UTF-8");
        // Elasticsearch is not up in a unit test, and ProminentNarrators is built to answer
        // with an empty list rather than throw when it cannot reach it, so the real one is
        // safe here and keeps the test honest about what the page renders.
        return new HomeController(new BookCatalog(), messages,
                new LegacyIdRedirects(Map.of("30611", "Ghurar-al-Hikam-Amidi:417")),
                new com.rewayaat.service.ProminentNarrators(
                        new com.rewayaat.service.NarratorService()));
    }

    @Test
    void home_populatesModelAttributes() {
        HomeController controller = controller();
        Model model = new ExtendedModelMap();

        String view = controller.home("query", 2, "book:asc", null, null, null, null, model);

        assertEquals("index", view);
        assertEquals("query", model.getAttribute("query"));
        assertEquals(2, model.getAttribute("page"));
        assertEquals("book:asc", model.getAttribute("sort_fields"));
    }

    /**
     * A v1 narration URL of a restored book moves, permanently, to that narration's page.
     * Search Console still holds some of them.
     */
    @Test
    void home_movesARestoredV1IdPermanently() {
        MockHttpServletRequest request = new MockHttpServletRequest();
        String view = controller().home("_id:30611", 1, null, null, null, null, request, new ExtendedModelMap());
        assertEquals("redirect:/hadith/Ghurar-al-Hikam-Amidi:417", view);
        assertEquals(HttpStatus.MOVED_PERMANENTLY, request.getAttribute(View.RESPONSE_STATUS_ATTRIBUTE));
    }

    /**
     * The home page is the site's candidate for "shia hadith", and used to open its title
     * with "HDP" while never using the word "Shia" outside an ignored keywords meta.
     */
    @Test
    void home_titleAndDescriptionCarryTheTargetPhrase() {
        Model model = new ExtendedModelMap();

        controller().home("", 1, null, null, null, null, null, model);

        String title = (String) model.getAttribute("seoTitle");
        String description = (String) model.getAttribute("seoDescription");
        assertTrue(title.toLowerCase().startsWith("shia hadith"),
                "title should lead with the target phrase, was: " + title);
        assertTrue(description.toLowerCase().contains("shia hadith"),
                "description should contain the target phrase, was: " + description);
    }

    /**
     * A relative canonical resolves against whichever host served the page, so the
     * rewayaat.info mirror was declaring itself canonical instead of consolidating.
     */
    @Test
    void home_canonicalIsAbsoluteAndOnTheCanonicalHost() {
        Model model = new ExtendedModelMap();

        controller().home("", 1, null, null, null, null, null, model);

        assertEquals("https://rewayaat.info/", model.getAttribute("canonicalUrl"));
    }

    @Test
    void home_publishesWebsiteAndOrganizationStructuredData() {
        Model model = new ExtendedModelMap();

        controller().home("", 1, null, null, null, null, null, model);

        String jsonLd = (String) model.getAttribute("jsonLd");
        assertTrue(jsonLd.contains("\"WebSite\""), "expected WebSite node");
        assertTrue(jsonLd.contains("SearchAction"), "expected a sitelinks SearchAction");
        assertTrue(jsonLd.contains("Organization"), "expected an Organization node");
    }

    /** Search result pages are thin and unbounded; only the bare home page is indexable. */
    @Test
    void home_searchResultPagesAreNoindexed() {
        Model bare = new ExtendedModelMap();
        Model search = new ExtendedModelMap();

        controller().home("", 1, null, null, null, null, null, bare);
        controller().home("prayer", 1, null, null, null, null, null, search);

        assertNull(bare.getAttribute("robotsDirective"));
        assertEquals("noindex, follow", search.getAttribute("robotsDirective"));
    }

    /** A filter alone is a search page too (issue #170, AC-C2): no words does not mean indexable. */
    @Test
    void home_aFilterAloneIsNoindexedAndABlankOneIsNot() {
        for (String[] pin : new String[][] {{"topic_tags", "prayer"}, {"book", "al-kafi"}, {"narrator", "n000394"}}) {
            Model filtered = new ExtendedModelMap();
            List<String> values = List.of(pin[1]);
            controller().home("", 1, null,
                    pin[0].equals("topic_tags") ? values : null,
                    pin[0].equals("book") ? values : null,
                    pin[0].equals("narrator") ? values : null, null, filtered);
            assertEquals("noindex, follow", filtered.getAttribute("robotsDirective"), pin[0]);
        }
        Model blank = new ExtendedModelMap();
        controller().home("", 1, null, List.of(""), List.of(" "), null, null, blank);
        assertNull(blank.getAttribute("robotsDirective"), "empty values are not a filter");
    }

    @Test
    void verifyRedirect_sendsTokenToSigninPage() {
        HomeController controller = controller();

        String redirect = controller.verifyRedirect("abc123", new MockHttpServletRequest());

        assertEquals("redirect:/signin.html?verify_token=abc123", redirect);
    }

    @Test
    void resetRedirect_sendsTokenToSigninPage() {
        HomeController controller = controller();

        String redirect = controller.resetRedirect("abc123", new MockHttpServletRequest());

        assertEquals("redirect:/signin.html?reset_token=abc123", redirect);
    }

    @Test
    @DisplayName("a reader arriving from an Arabic mail stays on the Arabic site")
    void verifyRedirect_keepsTheLanguage() {
        // The mail links to /ar/auth/verify; the prefix filter marks the request and
        // forwards. Dropping the language here would hand an Arabic reader the English
        // sign-in page at the last step of signing up.
        MockHttpServletRequest arabic = new MockHttpServletRequest();
        arabic.setAttribute(PageLocale.REQUEST_ATTRIBUTE, PageLocale.ARABIC);

        assertEquals("redirect:/ar/signin.html?verify_token=abc123",
                controller().verifyRedirect("abc123", arabic));
        assertEquals("redirect:/ar/signin.html?reset_token=abc123",
                controller().resetRedirect("abc123", arabic));
    }

    @Test
    void editReturnToAcceptsSitePathsAndRejectsEverythingElse() {
        assertEquals("/hadith/Al-Kafi-Volume-1-Kulayni:2",
                HomeController.safeReturnTo("/hadith/Al-Kafi-Volume-1-Kulayni:2"));
        assertEquals("/books/al-kafi?tag=prayer", HomeController.safeReturnTo("/books/al-kafi?tag=prayer"));

        // The editor is sent here after saving, so an off-site value is an open redirect.
        assertEquals("/", HomeController.safeReturnTo("https://evil.example/"));
        assertEquals("/", HomeController.safeReturnTo("//evil.example/"));
        assertEquals("/", HomeController.safeReturnTo("/\\evil.example/"));
        assertEquals("/", HomeController.safeReturnTo("javascript:alert(1)"));
        assertEquals("/", HomeController.safeReturnTo(null));
        assertEquals("/", HomeController.safeReturnTo("  "));
    }
}
