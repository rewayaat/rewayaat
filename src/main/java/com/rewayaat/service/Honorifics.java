package com.rewayaat.service;

import org.springframework.stereotype.Component;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * The salutation that follows one of the Fourteen, wherever this site names them.
 *
 * <p>The pages were printing «al-Jawād» and «al-Hādī» bare — in the generations key, in
 * the chains tab, beside a book's entry — which is not how a Shiʿi reader writes those
 * names and not how any of the books this site quotes writes them. The index holds the
 * bare form because it is a key; the salutation belongs to the reading of it, so it is
 * added here rather than written into the data, and no reindex is needed to change it.
 *
 * <p>Three salutations, not one: the Prophet takes the full ṣalawāt, Fāṭima takes the
 * feminine, and the Imams take «عليه السلام». A name this does not recognise is returned
 * untouched, because a narrator is not saluted and most names passing through here are
 * narrators' — the test for «is this one of the Fourteen» has to be exact.
 */
@Component("honorifics")
public class Honorifics {

    private static final String IMAM_EN = "(a.s.)";
    private static final String PROPHET_EN = "(s.a.w.)";
    private static final String IMAM_AR = "عليه السلام";
    private static final String LADY_AR = "عليها السلام";
    private static final String PROPHET_AR =
            "صلى الله عليه وآله";

    /** What is said before the name. An Imam is never named here as a narrator is. */
    private static final String IMAM_TITLE_EN = "Imam ";
    private static final String IMAM_TITLE_AR = "الإمام ";
    private static final String LADY_TITLE_EN = "Lady ";
    private static final String LADY_TITLE_AR = "السيدة ";

    /** The two of the Fourteen who are not Imams, by the roster's ids. */
    private static final String PROPHET_ID = "i00";
    private static final String LADY_ID = "i13";

    /** Every form the narrator index actually stores, in both scripts, and Fāṭima. */
    private static final Map<String, String> EN = Map.ofEntries(
            Map.entry("the Prophet", PROPHET_EN),
            Map.entry("ʿAlī", IMAM_EN),
            Map.entry("al-Ḥasan", IMAM_EN),
            Map.entry("al-Ḥusayn", IMAM_EN),
            Map.entry("al-Sajjād", IMAM_EN),
            Map.entry("al-Bāqir", IMAM_EN),
            Map.entry("al-Ṣādiq", IMAM_EN),
            Map.entry("al-Kāẓim", IMAM_EN),
            Map.entry("al-Riḍā", IMAM_EN),
            Map.entry("al-Jawād", IMAM_EN),
            Map.entry("al-Hādī", IMAM_EN),
            Map.entry("al-ʿAskarī", IMAM_EN),
            Map.entry("the Mahdī", IMAM_EN),
            Map.entry("Fāṭima al-Zahrāʾ", IMAM_EN));

    private static final Map<String, String> AR = Map.ofEntries(
            Map.entry("النبي", PROPHET_AR),
            Map.entry("علي", IMAM_AR),
            Map.entry("الحسن", IMAM_AR),
            Map.entry("الحسين", IMAM_AR),
            Map.entry("السجاد", IMAM_AR),
            Map.entry("الباقر", IMAM_AR),
            Map.entry("الصادق", IMAM_AR),
            Map.entry("الكاظم", IMAM_AR),
            Map.entry("الرضا", IMAM_AR),
            Map.entry("الجواد", IMAM_AR),
            Map.entry("الهادي", IMAM_AR),
            Map.entry("العسكري", IMAM_AR),
            Map.entry("المهدي", IMAM_AR),
            Map.entry("فاطمة", LADY_AR),
            Map.entry("الزهراء", LADY_AR));

    /**
     * Which of the Fourteen a narrator id names: {@code prophet}, {@code imam},
     * {@code lady}, or null for a narrator.
     *
     * <p>The index files all fourteen under {@code kind: "imam"}, which is true of twelve
     * of them. The Prophet is not an Imam and neither is Fāṭima, and every page that read
     * that one field was calling them one — «Imam The Prophet Muḥammad (a.s.)» beside a
     * chain, over a name that takes the ṣalawāt and not «ʿalayhi al-salām». The ids are
     * assigned by the hand-kept roster in {@code scripts/narrators/imams.py} and are the
     * only place the three are distinguishable, so the reading of them lives here, beside
     * the salutations it governs, and the wording hangs off it in the bundles.
     */
    public static String houseOf(Object personId) {
        String id = personId == null ? "" : personId.toString().trim();
        if (PROPHET_ID.equals(id)) {
            return "prophet";
        }
        if (LADY_ID.equals(id)) {
            return "lady";
        }
        if (id.length() == 3 && id.charAt(0) == 'i' && Character.isDigit(id.charAt(1))
                && Character.isDigit(id.charAt(2))) {
            int ordinal = Integer.parseInt(id.substring(1));
            return ordinal >= 1 && ordinal <= 12 ? "imam" : null;
        }
        return null;
    }

    /** One name, saluted if it is one of the Fourteen and left alone if it is not. */
    public static String of(Object name, boolean arabic) {
        String text = name == null ? "" : name.toString().trim();
        if (text.isEmpty()) {
            return "";
        }
        String salute = (arabic ? AR : EN).get(text);
        if (salute == null) {
            return text;
        }
        if (PROPHET_EN.equals(salute) || PROPHET_AR.equals(salute)) {
            return text + " " + salute;
        }
        boolean lady = LADY_AR.equals(salute) || text.startsWith("Fāṭima");
        String title = lady ? (arabic ? LADY_TITLE_AR : LADY_TITLE_EN) : (arabic ? IMAM_TITLE_AR : IMAM_TITLE_EN);
        return title + text.replaceFirst("^the ", "al-") + " " + salute;
    }

    /**
     * A page's own heading for one of the Fourteen, saluted by who he is and not by how the
     * index happens to spell him. The hero line prints «The Prophet Muḥammad» and «ʿAlī ibn
     * Abī Ṭālib», forms no map above holds, so {@link #of} left them bare. The house decides
     * the salutation; a heading that already carries it is left as it is.
     */
    public static String titled(Object name, Object personId, boolean arabic) {
        String text = name == null ? "" : name.toString().trim();
        String house = houseOf(personId);
        if (text.isEmpty() || house == null) {
            return text;
        }
        String salute = switch (house) {
            case "prophet" -> arabic ? PROPHET_AR : PROPHET_EN;
            case "lady" -> arabic ? LADY_AR : IMAM_EN;
            default -> arabic ? IMAM_AR : IMAM_EN;
        };
        String title = switch (house) {
            case "prophet" -> "";
            case "lady" -> arabic ? LADY_TITLE_AR : LADY_TITLE_EN;
            default -> arabic ? IMAM_TITLE_AR : IMAM_TITLE_EN;
        };
        return (text.startsWith(title) ? "" : title) + text + (text.endsWith(salute) ? "" : " " + salute);
    }

    /**
     * A narrator's record as the browser is given it: his names, and the names of the Imams he
     * lived under, with the title and the salutation in them. Every script that prints a name
     * prints what it is handed, so none of them has to know who is an Imam.
     */
    public static Map<String, Object> dressed(Map<String, Object> man) {
        if (man == null) {
            return null;
        }
        Map<String, Object> out = new LinkedHashMap<>(man);
        Object id = man.get("person_id") != null ? man.get("person_id") : man.get("id");
        out.computeIfPresent("display_ar", (k, v) -> titled(v, id, true));
        out.computeIfPresent("display_en", (k, v) -> titled(v, id, false));
        if (man.get("life") instanceof Map<?, ?> life) {
            Map<String, Object> lived = new LinkedHashMap<>();
            life.forEach((k, v) -> lived.put(String.valueOf(k), v));
            lived.computeIfPresent("imams", (k, v) -> each(v, false));
            lived.computeIfPresent("imams_ar", (k, v) -> each(v, true));
            out.put("life", lived);
        }
        return out;
    }

    private static Object each(Object names, boolean arabic) {
        return names instanceof List<?> list ? list.stream().map(name -> of(name, arabic)).toList() : names;
    }

    /** A list of them, each saluted, joined as the caller would have joined them. */
    public static String join(List<?> names, String separator, boolean arabic) {
        if (names == null || names.isEmpty()) {
            return "";
        }
        StringBuilder out = new StringBuilder();
        for (Object name : names) {
            String one = of(name, arabic);
            if (one.isEmpty()) {
                continue;
            }
            if (out.length() > 0) {
                out.append(separator);
            }
            out.append(one);
        }
        return out.toString();
    }
    /**
     * The titles that name one of the Fourteen and nobody else, for saluting inside a
     * sentence.
     *
     * <p>Deliberately not every form the maps above hold. «ʿAlī», «al-Ḥasan» and
     * «al-Ḥusayn» are borne by hundreds of narrators — al-Ḥasan ibn Maḥbūb among them —
     * and a blind replacement would salute them in their own names. These nine are
     * titles no narrator carries, and the lookahead keeps even those from firing on a
     * «al-Hādī ibn …» that is somebody's father.
     */
    private static final java.util.regex.Pattern TITLES_EN = java.util.regex.Pattern.compile(
            "(al-(?:\u1e62\u0101diq|B\u0101qir|Ri\u1e0d\u0101|K\u0101\u1e93im|Jaw\u0101d|H\u0101d\u012b"
            + "|\u02bfAskar\u012b|Sajj\u0101d|Mahd\u012b))(?!\\s*\\(|\\s+ibn\\b|\\s+b\\.)");

    private static final java.util.regex.Pattern TITLES_AR = java.util.regex.Pattern.compile(
            "(\u0627\u0644(?:\u0635\u0627\u062f\u0642|\u0628\u0627\u0642\u0631|\u0631\u0636\u0627"
            + "|\u0643\u0627\u0638\u0645|\u062c\u0648\u0627\u062f|\u0647\u0627\u062f\u064a"
            + "|\u0639\u0633\u0643\u0631\u064a|\u0633\u062c\u0627\u062f|\u0645\u0647\u062f\u064a))"
            + "(?!\\s*(?:\u0639\u0644\u064a\u0647|\u0635\u0644\u0649)|\\s+\u0628\u0646\\b)");

    /** What may stand before one of those titles and leave no room for «Imam». */
    private static final java.util.regex.Pattern CALLED_EN = java.util.regex.Pattern.compile(
            "(?:Imam|Jaʿfar|Mūsā|ʿAlī|Muḥammad|al-Ḥasan|al-Ḥusayn)\\s+$");
    private static final java.util.regex.Pattern CALLED_AR = java.util.regex.Pattern.compile(
            "(?:الإمام|الامام|جعفر|موسى|علي|محمد|الحسن|الحسين)\\s+$");

    /**
     * A sentence with one of them in it, saluted in place.
     *
     * <p>For prose the index supplies — the one-line summary a page opens with, which
     * says who a man kept company with. The salutation belongs to the reading of that
     * sentence as much as to a name printed on its own.
     */
    public static String salute(Object text, boolean arabic) {
        String body = text == null ? "" : text.toString();
        if (body.isEmpty()) {
            return body;
        }
        return (arabic ? TITLES_AR : TITLES_EN).matcher(body).replaceAll(found -> {
            // «Jaʿfar al-Ṣādiq» and «Imam al-Ṣādiq» have a word in front of the title already.
            boolean called = (arabic ? CALLED_AR : CALLED_EN).matcher(body.substring(0, found.start())).find();
            return (called ? "" : arabic ? IMAM_TITLE_AR : IMAM_TITLE_EN)
                    + found.group(1) + " " + (arabic ? IMAM_AR : IMAM_EN);
        });
    }

}
