package com.rewayaat.core;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Where a chain that runs on past its last narrator should stop.
 *
 * <p>{@link HadithDisplaySegmenter} closes a chain on a verb of saying. Where the report opens with a
 * question or a story, that verb stands after it: «سأل علي بن جعفر أخاه موسى بن جعفر عليهما السلام عن الرجل
 * يكون في السفينة … فقال» was shown as chain to the last word. Once the men of a chain are known, its end is
 * known too: the last of them, the blessing on him, and the «قال» that follows directly.
 *
 * <p>Nothing is cut where words of transmission, or a remark on the man himself («وكان من الواقفة»),
 * come next: the chain is still speaking there.
 */
final class ChainEnd {

    private static final int OFFSET_SLACK = 3;
    private static final int LEAST_LEFT = 12;
    private static final int LEAST_LEFT_UNKNOWN = 40;
    private static final int LEAST_LEFT_ENGLISH = 60;
    private static final int LOOK_AHEAD = 70;
    private static final int MOST_BETWEEN = 150;
    private static final int THIN_CHARS = 200;
    private static final int THIN_SPACING = 60;
    private static final Pattern CUES_EN = Pattern.compile("(?i)\\b(?:from|authority|narrated|reported|related|bin|ibn|b\\.|son of|told"
            + "|informed|chain|who)(?!\\w)");
    private static final Pattern SAYS_EN = Pattern.compile("(?i)\\b(?:said|says|narrate[ds]?|relate[ds]?|report(?:ed|s)|asked)"
            + "(?:\\s+(?:that|the following)|\\s*[,:])[\\s\"“‘'«]*");

    private static final Pattern WORD = Pattern.compile("\\S+");
    private static final Pattern MARKS = Pattern.compile("[\\u064b-\\u065f\\u0670\\u0640]");
    private static final Set<String> BLESSING = Set.of(
            "عليه", "عليهم", "عليهما", "عليها", "السلام", "السلم", "صلوات", "الله", "صلي", "واله", "اله", "وسلم",
            "سلم", "وعلي", "علي", "اهل", "بيته", "رضي", "رحمه", "رحمة", "عنه", "عنهما", "عنهم", "عز", "وجل", "تعالي",
            "تبارك", "اجمعين", "الطاهرين", "الطيبين", "ابائه", "وابائه", "وعليهم", "ع", "ص", "عج", "جميعا", "قدس");
    private static final Set<String> SAID = Set.of("قال", "يقول", "فقال", "قالا", "يقولان", "قالوا", "قالت");
    private static final Pattern TRANSMITS = Pattern.compile("(?:^|\\s)(?:و|ف)?(?:حدث\\S*|اخبر\\S*|انبا\\S*|رفع\\S*|باسناد\\S*"
            + "|يرفع\\S*|بن|ابن|ابني|رواه|روي|رواية|عمن|ذكره|نحوه|مثله|سمع\\S*)(?=\\s|$)");
    private static final Pattern ASKS = Pattern.compile("^(?:انه سمع|انه سئل)");
    private static final Pattern OPENS = Pattern.compile("^(?:عن|في|ان|انه|انهما|انها|انهم|فيما|فيمن|سئل|سئلا|اذا|لما|يساله|ا)(?=\\s)");
    private static final Pattern REMARK = Pattern.compile("^(?:وكان|وهو|وهي|سنة|من |ممن|الي|الاسناد|وعلي|و |بخط|يوم )");
    private static final Pattern WROTE_TO = Pattern.compile("^الي (?:\\S+ ){1,9}?(?:السلام|السلم|واله|ع)(?: قال| فقال)?(?= )");

    private static final Pattern HONOURS = Pattern.compile("(?i)(?:\\s|[,.:;'\"’‘“”\\-–—]|\\([^)]{0,90}\\)|\\[[^\\]]{0,60}\\]"
            + "|\\b(?:a\\.?s\\.?|s\\.?a\\.?w\\.?a?\\.?s?\\.?|r\\.?a\\.?|rh|ajf)\\b"
            + "|(?:may )?(?:peace|blessings?|prayers?)(?: and (?:peace|blessings?|prayers?))*(?: of (?:Allah|God))? (?:be )?(?:up)?on "
            + "(?:him|them|her)(?: both| all)?(?:,? and (?:up)?on )?(?:(?:and )?his (?:pure |holy )?(?:family|progeny|household))?"
            + "|may (?:Allah|God)(?: \\(swt\\))? (?:be pleased with|have mercy (?:up)?on|sanctify) "
            + "(?:him|them|her|his (?:soul|secret))(?: both)?)*+"
            + "(?:(?:,|\\s)*(?:(?:who|that|and|as|from whom)\\s+)*(?:he|she|they|the Imam|Imam)?\\s*(?:\\(a\\.?s\\.?\\)\\s*)?"
            + "(?:has|have|had)?\\s*(?:both )?(?:said|says|saying|say|told (?:him|me|us)|stated|narrated|reported|related)"
            + "(?:\\s+(?:the following|that he (?:had )?(?:said|heard)|to (?:him|me|us)|as follows))?(?:\\s*that)?(?=\\W|$))?"
            + "[\\s,:;\"“‘'’«]*");
    private static final Pattern TRANSMITS_EN = Pattern.compile("\\b(?:narrated|reported|related|informed|told (?:us|me)"
            + "|from his (?:father|brother|uncle|forefathers)|on the authority|bin|ibn|b\\.|chain|from (?:al-|Abu|Abi|Ibn|[A-Z]))"
            + "|^that (?:he|she|they|I) (?:had )?heard ");
    /** «(Imam (a.s) was asked) concerning…»: the subject belongs with what he was asked. */
    private static final Pattern SUBJECT = Pattern.compile("\\(Imam \\(a\\.s\\)\\s*$");

    private ChainEnd() {
    }

    /** Where the Arabic chain ends after its last narrator, or -1 to leave it as it is. */
    static int arabic(String chain, Object people) {
        int name = lastStep(chain, people);
        if (name < 0) {
            return -1;
        }
        int end = pastBlessing(chain, name);
        String rest = plain(chain.substring(end));
        if (rest.length() < LEAST_LEFT) {
            return -1;
        }
        String ahead = rest.substring(0, Math.min(LOOK_AHEAD, rest.length()));
        if (TRANSMITS.matcher(ahead).find() && !ASKS.matcher(rest).find()) {
            return -1;
        }
        // «وكتب صفوان بن يحيى إلى أبي الحسن عليه السلام يسأله»: whom he wrote to is part of the chain.
        Matcher wrote = WROTE_TO.matcher(rest);
        if (wrote.find()) {
            int words = wrote.group().split(" ").length;
            Matcher word = WORD.matcher(chain);
            int at = end;
            while (words > 0 && word.find(at)) {
                at = word.end();
                words -= plain(word.group()).isEmpty() ? 0 : 1;
            }
            return plain(chain.substring(at)).length() < LEAST_LEFT ? -1 : at;
        }
        if (REMARK.matcher(rest).find() || !OPENS.matcher(rest).find() && rest.length() < LEAST_LEFT_UNKNOWN) {
            return -1;
        }
        return end;
    }

    /**
     * Where the English chain ends after its last narrator, or -1. Only where the English links the same man
     * the Arabic ends on: a name the translation leaves unlinked would otherwise be cut off.
     */
    static int english(String chain, Object links, Object people) {
        Map<?, ?> link = furthest(links);
        Map<?, ?> step = lastInARow(people);
        if (link == null || step == null) {
            return sayingAfter(chain, link == null ? 0 : end(link));
        }
        String last = text(step, "p");
        if (step != furthest(people)) {
            for (Object row : (List<?>) links) {
                if (row instanceof Map<?, ?> one && one.get("e") instanceof Number && last.equals(text(one, "p"))) {
                    link = one;
                    break;
                }
            }
        }
        if (last.isEmpty() || !last.equals(text(link, "p"))) {
            return sayingAfter(chain, end(link));
        }
        int name = end(link);
        if (name > chain.length()) {
            return -1;
        }
        Matcher honours = HONOURS.matcher(chain);
        int end = honours.find(name) && honours.start() == name ? honours.end() : name;
        String rest = chain.substring(end).trim();
        if (rest.length() >= LEAST_LEFT_ENGLISH && TRANSMITS_EN.matcher(rest.substring(0, LEAST_LEFT_ENGLISH)).find()) {
            return sayingAfter(chain, name);
        }
        if (rest.length() < LEAST_LEFT_ENGLISH
                || TRANSMITS_EN.matcher(rest.substring(0, Math.min(LEAST_LEFT_ENGLISH, rest.length()))).find()) {
            return -1;
        }
        Matcher subject = SUBJECT.matcher(chain.substring(0, end));
        return rest.startsWith("was asked)") && subject.find() ? subject.start() : end;
    }

    /** The first «said» or «narrated that» after the last name the translation links, in a chain far too thin to be one. */
    static int sayingAfter(String chain, int from) {
        int cues = (int) CUES_EN.matcher(chain).results().count();
        if (chain.length() < THIN_CHARS || chain.length() <= THIN_SPACING * (1 + cues) || from > chain.length()) {
            return -1;
        }
        Matcher says = SAYS_EN.matcher(chain);
        return says.find(from) && chain.length() - says.end() >= LEAST_LEFT_ENGLISH ? says.end() : -1;
    }

    /**
     * The last of the men who stand in a list. A name that turns up a hundred and fifty characters after the one
     * before it is somebody in the story: «… فقال يا أمير المؤمنين».
     */
    private static Map<?, ?> lastInARow(Object people) {
        if (!(people instanceof List<?> list)) {
            return null;
        }
        List<Map<?, ?>> steps = new ArrayList<>();
        for (Object row : list) {
            if (row instanceof Map<?, ?> one && one.get("s") instanceof Number && one.get("e") instanceof Number) {
                steps.add(one);
            }
        }
        steps.sort(Comparator.comparingInt(one -> ((Number) one.get("s")).intValue()));
        Map<?, ?> last = null;
        for (Map<?, ?> one : steps) {
            if (last != null && ((Number) one.get("s")).intValue() - end(last) > MOST_BETWEEN) {
                break;
            }
            last = one;
        }
        return last;
    }

    /** The end of the last narrator's name in the chain, where it stands as it is stored. */
    private static int lastStep(String chain, Object people) {
        Map<?, ?> step = lastInARow(people);
        if (step == null || !(step.get("s") instanceof Number start)) {
            return -1;
        }
        String words = text(step, "t");
        for (int off = 0; off <= OFFSET_SLACK && !words.isEmpty(); off++) {
            for (int at : new int[] {start.intValue() - off, start.intValue() + off}) {
                if (at >= 0 && chain.startsWith(words, at)) {
                    return at + words.length();
                }
            }
        }
        return -1;
    }

    private static int pastBlessing(String chain, int from) {
        List<int[]> words = new ArrayList<>();
        Matcher word = WORD.matcher(chain);
        for (int at = from; word.find(at); at = word.end()) {
            words.add(new int[] {word.start(), word.end()});
        }
        int end = from;
        int depth = 0;
        int k = 0;
        for (; k < words.size(); k++) {
            String raw = chain.substring(words.get(k)[0], words.get(k)[1]);
            if (depth > 0 || raw.startsWith("(") || raw.startsWith("[")) {
                depth += count(raw, '(') + count(raw, '[') - count(raw, ')') - count(raw, ']');
            } else {
                String said = plain(raw);
                boolean and = said.equals("و") && k + 1 < words.size()
                        && BLESSING.contains(plain(chain.substring(words.get(k + 1)[0], words.get(k + 1)[1])));
                boolean leadsIn = (said.equals("عنه") || said.equals("علي")) && (k == 0
                        || !BLESSING.contains(plain(chain.substring(words.get(k - 1)[0], words.get(k - 1)[1]))));
                if (!said.isEmpty() && !and && !said.startsWith("عليهال") && !said.startsWith("عليهماال")
                        && (!BLESSING.contains(said) || leadsIn)) {
                    break;
                }
            }
            end = words.get(k)[1];
        }
        int next = k;
        if (next + 1 < words.size() && word(chain, words, next).equals("انه") && SAID.contains(word(chain, words, next + 1))) {
            next++;
        }
        if (next < words.size() && SAID.contains(word(chain, words, next))) {
            end = words.get(next)[1];
            if (next + 1 < words.size() && Set.of("له", "لهم").contains(word(chain, words, next + 1))) {
                end = words.get(next + 1)[1];
            }
        }
        return end;
    }

    private static String word(String chain, List<int[]> words, int at) {
        return plain(chain.substring(words.get(at)[0], words.get(at)[1]));
    }

    private static int count(String word, char mark) {
        return (int) word.chars().filter(c -> c == mark).count();
    }

    private static Map<?, ?> furthest(Object rows) {
        Map<?, ?> last = null;
        if (rows instanceof List<?> list) {
            for (Object row : list) {
                if (row instanceof Map<?, ?> one && one.get("e") instanceof Number && (last == null || end(one) >= end(last))) {
                    last = one;
                }
            }
        }
        return last;
    }

    private static int end(Map<?, ?> row) {
        return ((Number) row.get("e")).intValue();
    }

    private static String text(Map<?, ?> row, String key) {
        Object value = row.get(key);
        return value == null ? "" : String.valueOf(value);
    }

    /** Words without vowels, punctuation or the letter forms the editions differ over. */
    private static String plain(String words) {
        String bare = MARKS.matcher(words).replaceAll("").replaceAll("[أإآٱ]", "ا").replaceAll("[ىی]", "ي").replace('ک', 'ك');
        return bare.replaceAll("(?<=^|\\s)[\\p{Punct}،؛«»“”؟۝]+|[\\p{Punct}،؛«»“”؟۝]+(?=\\s|$)", " ").replaceAll("\\s+", " ").trim();
    }
}
