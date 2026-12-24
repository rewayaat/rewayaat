package com.rewayaat.service;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

class BookCatalogShelfOrderTest {

    private static BookCatalog.Book book(String slug, long count) {
        return new BookCatalog.Book(slug, slug, count, List.of());
    }

    @Test
    void fourBooksFirstThenOldestCompilerFirstThenUnknownBySize() {
        List<BookCatalog.Book> books = new ArrayList<>(List.of(
                book("mizan-al-hikma", 4612),
                book("ghurar-al-hikam", 11012),
                book("some-new-book", 50),
                book("another-new-book", 900),
                book("al-tawhid", 600),
                book("al-amali", 1000),
                book("al-istibsar", 5551),
                book("tahdhib-al-ahkam", 7008),
                book("risalat-al-huquq", 51),
                book("man-la-yahduruh-al-faqih", 6379),
                book("al-kafi", 14242),
                book("kitab-al-zuhd", 300)));

        books.sort(BookCatalog.SHELF_ORDER);

        assertEquals(List.of(
                "al-kafi", "man-la-yahduruh-al-faqih", "tahdhib-al-ahkam",
                "al-istibsar",                                               // the Four Books
                "risalat-al-huquq", "kitab-al-zuhd",                         // by compiler's death
                "al-amali", "al-tawhid",                                     // al-Saduq: larger first
                "ghurar-al-hikam", "mizan-al-hikma",
                "another-new-book", "some-new-book"),                        // unlisted: by size
                books.stream().map(BookCatalog.Book::slug).toList());
    }
}
