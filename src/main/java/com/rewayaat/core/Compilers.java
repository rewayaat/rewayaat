package com.rewayaat.core;

import java.util.Map;

/**
 * Who wrote a narration down: the man at the end of its chain that the chain itself never names.
 *
 * <p>Read from the last word of the id's book part, because two books share the titles «al-Amālī»
 * and «al-Ghayba» and the title alone would credit one man with the other's work.
 */
public final class Compilers {

    /** One man, as he is known, in each language. */
    public record Compiler(String en, String ar) {
    }

    private static final Map<String, Compiler> BY_ID = Map.ofEntries(
            Map.entry("Kulayni", new Compiler("al-Kulaynī", "الكليني")),
            Map.entry("Saduq", new Compiler("al-Ṣadūq", "الصدوق")),
            Map.entry("Tusi", new Compiler("al-Ṭūsī", "الطوسي")),
            Map.entry("Mufid", new Compiler("al-Mufīd", "المفيد")),
            Map.entry("Numani", new Compiler("al-Nuʿmānī", "النعماني")),
            Map.entry("Ahwazi", new Compiler("al-Ḥusayn b. Saʿīd al-Ahwāzī", "الحسين بن سعيد الأهوازي")),
            Map.entry("Qummi", new Compiler("Ibn Qūlawayh", "ابن قولويه")),
            Map.entry("Tabrisi", new Compiler("al-Ṭabrisī", "الطبرسي")),
            Map.entry("Muhsini", new Compiler("al-Muḥsinī", "المحسني")),
            Map.entry("Ghadairi", new Compiler("Ibn al-Ghaḍāʾirī", "ابن الغضائري")),
            Map.entry("Radi", new Compiler("al-Sharīf al-Raḍī", "الشريف الرضي")));

    private Compilers() {
    }

    /** The compiler of the book this narration is in, or null when the id does not say. */
    public static Compiler of(String id) {
        String book = id == null ? "" : id.replaceFirst(":.*$", "");
        return BY_ID.get(book.substring(book.lastIndexOf('-') + 1));
    }
}
