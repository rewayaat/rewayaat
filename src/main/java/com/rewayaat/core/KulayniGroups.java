package com.rewayaat.core;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

/**
 * Who al-Kulaynī meant by «عدة من أصحابنا».
 *
 * <p>He said so himself, in three lists al-ʿAllāma al-Ḥillī reports (Khulāṣat al-aqwāl, third
 * note): the group differs with the man it narrates from. The step after the group therefore
 * says which list applies, and the panel was wrong to call it a step the compiler did not name.
 *
 * <p>The phrase is his only where he is the one speaking: at the head of a chain in al-Kāfī, or
 * right after his own name (or «الكافي:», or al-Ṭūsī's «وعنه») in a book quoting him. Anywhere else it is some other
 * narrator's group, and nobody listed those.
 */
public final class KulayniGroups {

    /** The members of the group, on a step whose list is known. */
    public static final String MEMBERS = "m";
    /** Set where the list is one of two, because the next man himself is undecided. */
    public static final String EITHER = "me";

    private static final String KULAYNI = "n001052";
    private static final String GROUP = "عدة من أصحابنا";
    private static final String OPEN_MARK = "<span class=\"chain-group\">";
    private static final Pattern ENGLISH_GROUP = Pattern.compile(
            "(?i)\\b(?:a )?(?:number|group|several) of our (?:people|companions|associates|colleagues|fellows)\\b");

    private record Member(String nameEn, String nameAr, String id, String slug) { }

    private static final Member ALI_IBN_IBRAHIM = new Member("ʿAlī b. Ibrāhīm b. Hāshim",
            "علي بن إبراهيم بن هاشم", "n000706", "ali-ibn-ibrahim-ibn-hashim");

    /** The man the group narrates from, to the group. «محمد بن الحسن» has no page: scholars differ on him. */
    private static final Map<String, List<Member>> LISTS = Map.of(
            "n000220", List.of(
                    new Member("Muḥammad b. Yaḥyā", "محمد بن يحيى", "n034836", "muhammad-ibn-yahya-al-attar"),
                    new Member("ʿAlī b. Mūsā al-Kumandānī", "علي بن موسى الكمنداني", "n002882", "ali-ibn-musa-al-kamandani"),
                    new Member("Dāwūd b. Kūra", "داود بن كورة", "n000442", "dawud-ibn-kawra"),
                    new Member("Aḥmad b. Idrīs", "أحمد بن إدريس", "n000250", "ahmad-ibn-idris-ibn-ahmad"),
                    ALI_IBN_IBRAHIM),
            "n000205", List.of(
                    ALI_IBN_IBRAHIM,
                    new Member("ʿAlī b. Muḥammad b. ʿAbd Allāh b. Udhayna", "علي بن محمد بن عبد الله ابن أذينة", "n000709", "ali-ibn-abi-al-qasim-abd-allah"),
                    new Member("Aḥmad b. ʿAbd Allāh b. Umayya", "أحمد بن عبد الله بن أمية", "n017847", "ahmad-ibn-abd-allah-ibn-ahmad"),
                    new Member("ʿAlī b. al-Ḥasan", "علي بن الحسن", "n057432", "ali-ibn-al-husayn-al-sadabadi")),
            "n000515", List.of(
                    new Member("ʿAlī b. Muḥammad b. ʿAllān", "علي بن محمد بن علان", "n000708", "ali-ibn-muhammad-ibn-ibrahim"),
                    new Member("Muḥammad b. Abī ʿAbd Allāh", "محمد بن أبي عبد الله", "n034480", "muhammad-ibn-jafar-ibn-muhammad-ibn-awn"),
                    new Member("Muḥammad b. al-Ḥasan", "محمد بن الحسن", "", ""),
                    new Member("Muḥammad b. ʿAqīl al-Kulaynī", "محمد بن عقيل الكليني", "n003129", "muhammad-b-aqil-al-kulayni")));

    private KulayniGroups() {
    }

    /**
     * The stored chain with each of his groups carrying its members, for the page and for the
     * search card alike. Returns what it was given when there is nothing to add.
     */
    public static Object name(Object chainPeople, String book, String arabic, String prefix) {
        if (!(chainPeople instanceof List<?> steps)) {
            return chainPeople;
        }
        List<Object> out = new ArrayList<>(steps);
        boolean changed = false;
        for (int i = 0; i + 1 < steps.size(); i++) {
            if (!(steps.get(i) instanceof Map<?, ?> step) || !"collective".equals(text(step, "k"))
                    || !isHis(steps, i, step, book, arabic)
                    || !(steps.get(i + 1) instanceof Map<?, ?> next)) {
                continue;
            }
            List<Member> members = LISTS.get(text(next, "p"));
            boolean either = members == null && text(next, "p").isEmpty()
                    && "أحمد بن محمد".equals(plain(text(next, "t")));
            if (members == null && !either) {
                continue;
            }
            Map<String, Object> named = new LinkedHashMap<>();
            step.forEach((key, value) -> named.put(String.valueOf(key), value));
            if (either) {
                named.put(EITHER, true);
            } else {
                named.put(MEMBERS, members.stream().map(member -> row(member, prefix)).toList());
            }
            out.set(i, named);
            changed = true;
        }
        return changed ? out : chainPeople;
    }

    /**
     * The chain's HTML with the words for a named group marked, so that the page can light the group's frame in
     * the tree with them. Nothing is marked where no step has its members ({@link #name}).
     */
    public static String mark(String html, Object namedSteps) {
        if (html == null || html.isBlank() || !(namedSteps instanceof List<?> steps)) {
            return html;
        }
        String out = html;
        for (Object item : steps) {
            if (item instanceof Map<?, ?> step && step.get(MEMBERS) != null && !text(step, "t").isBlank()) {
                out = ENGLISH_GROUP.matcher(out.replace(text(step, "t"), OPEN_MARK + text(step, "t") + "</span>"))
                        .replaceAll(OPEN_MARK + "$0</span>");
                break;
            }
        }
        return out;
    }

    private static boolean isHis(List<?> steps, int i, Map<?, ?> step, String book, String arabic) {
        String words = plain(text(step, "t"));
        boolean alone = words.equals(GROUP);
        if (!alone && !words.endsWith(" و" + GROUP) && !words.endsWith(" و " + GROUP)) {
            return false;
        }
        boolean afterHim = i > 0 && steps.get(i - 1) instanceof Map<?, ?> before
                && KULAYNI.equals(text(before, "p"));
        String lead = "";
        if (arabic != null && step.get("s") instanceof Number at && at.intValue() <= arabic.length()) {
            lead = plain(arabic.substring(Math.max(0, at.intValue() - 40), at.intValue()));
        }
        if ("Al-Kāfi".equals(book)) {
            return afterHim || !alone || !(lead.equals("عن") || lead.endsWith(" عن"));
        }
        // al-Ṭūsī carries on from a chain of his with «وعنه عن عدة من أصحابنا», and the resolver
        // stores no step for that «عنه».
        // «محمد بن يعقوب عن الحسين بن محمد … وعدة من أصحابنا عن سهل»: a second source of his.
        boolean second = lead.endsWith(" و") && steps.subList(0, i).stream()
                .anyMatch(one -> one instanceof Map<?, ?> row && KULAYNI.equals(text(row, "p")));
        return afterHim || second || lead.contains("الكافي") || lead.endsWith("محمد بن يعقوب عن")
                || (("Tahdhīb al-Aḥkām".equals(book) || "Al-Istibṣār".equals(book)) && lead.endsWith("عنه عن"));
    }

    private static Map<String, String> row(Member member, String prefix) {
        String at = prefix == null ? "" : prefix;
        Map<String, String> row = new LinkedHashMap<>();
        row.put("name", at.isEmpty() ? member.nameEn() : member.nameAr());
        row.put("words", member.nameAr());
        row.put("person", member.id());
        row.put("slug", member.slug());
        row.put("href", member.id().isEmpty() ? "" : at + "/narrator/" + member.id() + "/" + member.slug());
        return row;
    }

    private static String text(Map<?, ?> row, String key) {
        Object value = row.get(key);
        return value == null ? "" : String.valueOf(value);
    }

    private static String plain(String words) {
        return words.replaceAll("[\\u0640\\u064b-\\u065f\\u0670]", "").replaceAll("\\s+", " ").trim();
    }
}
