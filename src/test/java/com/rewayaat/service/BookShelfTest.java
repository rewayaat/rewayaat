package com.rewayaat.service;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class BookShelfTest {

    private static BookCatalog.Book book(String slug, long count) {
        return new BookCatalog.Book(slug, slug, count, List.of());
    }

    @Test
    void booksStandInTheCatalogsOrder() {
        // The catalog decides the order (the Four Books, then by the compiler's death);
        // the shelf must not re-sort it by size, which put Ghurar before al-Faqih.
        List<BookShelf.Shelved> shelf = BookShelf.arrange(List.of(
                book("al-amali", 1469), book("al-kafi", 14242), book("fada-il-al-shi-a", 45)));

        assertEquals(List.of("al-amali", "al-kafi", "fada-il-al-shi-a"),
                shelf.stream().map(s -> s.book().slug()).toList());
    }

    @Test
    void aSmallerCollectionIsAShorterThinnerBook() {
        List<BookShelf.Shelved> shelf = BookShelf.arrange(List.of(book("al-kafi", 14242), book("fada-il-al-shi-a", 45)));

        assertTrue(scale(shelf.get(0)) > 0.97, shelf.get(0).style());
        assertTrue(scale(shelf.get(1)) < 0.9, shelf.get(1).style());
        assertTrue(depth(shelf.get(0)) > depth(shelf.get(1)));
        // The fore-edge is drawn as a side face of real depth now, not as stacked 1px
        // shadows, so the page block of the largest book has to be thick enough to see
        // and the smallest still has to have one.
        assertTrue(depth(shelf.get(0)) >= 18.0, shelf.get(0).style());
        assertTrue(depth(shelf.get(1)) >= 3.0 && depth(shelf.get(1)) <= 6.0, shelf.get(1).style());
        assertTrue(shelf.get(0).style().endsWith("--gilt:url(/img/books/gilt/al-kafi.webp)"));
    }

    /**
     * Every book the site serves today has a drawn cover. A book added later still
     * stands on the shelf, in plain leather, until scripts/book-covers draws one.
     */
    @Test
    void theCoversAreOnTheClasspath() {
        for (String slug : List.of("al-kafi", "man-la-yahduruh-al-faqih", "nahj-al-balagha", "al-amali",
                "al-khisal", "kitab-al-ghayba", "thawab-al-a-mal-wa-iqab-al-a-mal", "uyun-akhbar-al-rida",
                "ma-ani-al-akhbar", "kamil-al-ziyarat", "al-tawhid", "mu-jam-al-ahadith-al-mu-tabara",
                "kitab-al-zuhd", "kitab-al-du-afa", "kitab-al-mu-min", "sifat-al-shi-a", "risalat-al-huquq",
                "fada-il-al-shi-a", "ghurar-al-hikam", "mizan-al-hikma", "mishkat-al-anwar", "tahdhib-al-ahkam")) {
            assertTrue(BookShelf.hasCover(slug), slug);
            // The bookcase draws lighter copies, from scripts/book-covers/shelf.py.
            for (String size : List.of("", "-400")) {
                assertNotNull(getClass().getResource("/static/img/books/shelf/" + slug + size + ".webp"), slug + size);
            }
        }
        assertFalse(BookShelf.hasCover("a-book-not-yet-drawn"));
    }

    @Test
    void aCardsBookIsAsThickAsItsShareOfTheBook() {
        BookShelf.Thumb kafi = BookShelf.thumb("al-kafi");

        assertTrue(kafi.hasCover());
        assertEquals("/img/books/covers/al-kafi-160.webp", kafi.src());
        assertEquals("#142c20", kafi.leather());
        assertEquals("--pages:2.0px", kafi.style(1));
        assertEquals("--pages:8.0px", kafi.style(594 * 2));
        assertFalse(BookShelf.thumb("a-book-not-yet-drawn").hasCover());
    }

    private static double scale(BookShelf.Shelved s) {
        return Double.parseDouble(s.style().substring("--scale:".length(), s.style().indexOf(';')));
    }

    /** The px depth of the page block, as the shelf's CSS reads it from --depth. */
    private static double depth(BookShelf.Shelved s) {
        String style = s.style();
        int at = style.indexOf("--depth:") + "--depth:".length();
        return Double.parseDouble(style.substring(at, style.indexOf("px", at)));
    }
}
