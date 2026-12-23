package com.rewayaat.mcp;

import com.rewayaat.service.ArabicNames;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import org.springframework.stereotype.Component;

/**
 * Turns the book a caller names into the book the corpus holds.
 *
 * <p>The books are filed under one exact spelling («Al-Kāfi»), and a filter on any other found
 * nothing: a search in "Kafi" came back empty with a note calling that authoritative. A name that
 * can only mean one book is now read as that book, and one that cannot is an error that lists them.
 */
@Component
public class BookNames {

    private final NarrationRepository repository;
    private volatile Set<String> books;

    public BookNames(NarrationRepository repository) {
        this.repository = repository;
    }

    /** The corpus's own name for the book, or "" where none was given. */
    public String resolve(String given) throws Exception {
        if (given == null || given.isBlank()) {
            return "";
        }
        if (books == null) {
            books = repository.books().keySet();
        }
        return match(given.trim(), books);
    }

    static String match(String given, Set<String> books) {
        if (books.contains(given) || books.isEmpty()) {
            return given;
        }
        String wanted = plain(given);
        List<String> close = new ArrayList<>();
        for (String book : books) {
            String latin = plain(book);
            String arabic = plain(ArabicNames.book(book));
            if (!wanted.isEmpty() && (latin.equals(wanted) || arabic.equals(wanted))) {
                return book;
            }
            if (wanted.length() >= 4 && (latin.contains(wanted) || arabic.contains(wanted))) {
                close.add(book);
            }
        }
        if (close.size() == 1) {
            return close.get(0);
        }
        throw new IllegalArgumentException("No single book is called '" + given + "'. This says nothing "
                + "about what the corpus holds: name the book as it is spelled here. The books are: "
                + String.join("; ", close.isEmpty() ? books : close) + ".");
    }

    /** Letters only, without vowel marks, hamza seats, the article or the word «kitāb». */
    private static String plain(String name) {
        if (name == null) {
            return "";
        }
        return Normalizer.normalize(name, Normalizer.Form.NFD).replaceAll("\\p{M}", "")
                .toLowerCase(Locale.ROOT).replaceAll("[ʿʾ'‘’`ـ]", "")
                .replaceAll("(?<![\\p{L}])(al|kitab|كتاب)(?![\\p{L}])", " ")
                .replaceAll("(?<![\\p{L}])ال", "").replace('ى', 'ي').replace('ة', 'ه')
                .replaceAll("[^\\p{L}]", "");
    }
}
