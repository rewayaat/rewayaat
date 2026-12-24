package com.rewayaat.mcp.tools;

import com.rewayaat.mcp.McpTool;
import com.rewayaat.mcp.NarrationRepository;
import com.rewayaat.mcp.NarrationView;
import com.rewayaat.mcp.TafsirPassages;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.stereotype.Component;

/** What the Shia commentaries say of a verse, asked for by the verse rather than through a narration. */
@Component
public class TafsirForVerseTool implements McpTool {

    /** An extract from each commentary; the whole of one can pass 80,000 characters. */
    private static final int EXTRACT = 1_800;
    /** Asked for one commentary by name, it is given at length. */
    private static final int ONE_TAFSIR = 6_000;
    private static final int PER_TAFSIR = 2;

    /** Id, and what a reader would call it. Order is the order they are shown in. */
    private static final Map<String, String> TAFSIRS = new LinkedHashMap<>();

    static {
        TAFSIRS.put("al-mizan", "Al-Mīzān, al-Ṭabāṭabāʾī (English)");
        TAFSIRS.put("enlightening-commentary", "An Enlightening Commentary into the Light of the Holy Quran (English)");
        TAFSIRS.put("pooya-mir-ahmad-ali", "Pooya / Mir Ahmad Ali (English)");
        TAFSIRS.put("imam-askari", "The tafsir attributed to Imam al-ʿAskarī (English)");
        TAFSIRS.put("khomeini-hamd", "Khomeini on Sūrat al-Ḥamd (English)");
        TAFSIRS.put("fatima-zahra", "Fatima Zahra in the Noble Quran (English)");
        TAFSIRS.put("quranic-reflections", "Quranic Reflections, Academy of Islam (English)");
        TAFSIRS.put("ar-al-mizan", "Al-Mīzān, al-Ṭabāṭabāʾī (Arabic original)");
        TAFSIRS.put("ar-amthal", "Al-Amthal, Makārim al-Shīrāzī (Arabic)");
        TAFSIRS.put("ar-kanz-al-daqaiq", "Kanz al-Daqāʾiq, al-Mashhadī (Arabic)");
    }

    private final NarrationRepository repository;
    private final TafsirPassages passages;

    public TafsirForVerseTool(NarrationRepository repository, TafsirPassages passages) {
        this.repository = repository;
        this.passages = passages;
    }

    @Override
    public String name() {
        return "tafsir_for_verse";
    }

    @Override
    public String title() {
        return "Shia commentary on a Qur'anic verse";
    }

    @Override
    public String description() {
        return "Given a Qur'anic verse as `surah:ayah`, returns what Shia commentaries say about it: an "
                + "extract from each that covers the verse, with a link to the source.\n\n"
                + "Read `covers` before quoting. Commentators often treat several verses together, and a "
                + "passage on '2:255-257' may say something about 2:257 that is not about 2:255. Quote a "
                + "commentary by name and link to its `url`; an extract that ends in «…» has more in the "
                + "source, so do not say what a commentary leaves out on the strength of an extract. Pass "
                + "`tafsir` for more of one commentary.\n\n"
                + "The set is not complete: Al-Mīzān is held in English for the first surahs only, so for "
                + "most verses read its Arabic original, `ar-al-mizan`; and Kanz al-Daqāʾiq is held for "
                + "612 verses. A commentary missing here has not been shown to be silent on "
                + "the verse. For narrations about the verse, use `hadith_for_verse`.";
    }

    @Override
    public Map<String, Object> inputSchema() {
        return Map.of(
                "type", "object",
                "properties", Map.of(
                        "verse", Map.of(
                                "type", "string",
                                "description", "The verse as `surah:ayah`, e.g. '2:255' for Ayat al-Kursī."),
                        "tafsir", Map.of(
                                "type", "string",
                                "enum", List.copyOf(TAFSIRS.keySet()),
                                "description", "Only this commentary, at greater length. Use the `id` from an "
                                        + "earlier answer."),
                        "language", Map.of(
                                "type", "string",
                                "enum", List.of("en", "ar"),
                                "description", "Only commentaries written in this language. Default: both.")),
                "required", List.of("verse"));
    }

    @Override
    public Map<String, Object> call(Map<String, Object> arguments) throws Exception {
        String asked = ToolArguments.requiredString(arguments, "verse");
        String tafsir = ToolArguments.optionalString(arguments, "tafsir", "");
        String language = ToolArguments.optionalString(arguments, "language", "");
        if (!tafsir.isEmpty() && !TAFSIRS.containsKey(tafsir)) {
            throw new IllegalArgumentException("No commentary with id '" + tafsir + "'. The ids are: "
                    + String.join(", ", TAFSIRS.keySet()) + ".");
        }
        NarrationRepository.Verse verse = repository.verse(asked);
        if (verse == null) {
            throw new IllegalArgumentException("No verse '" + asked + "' in the Qur'an index. Give it as "
                    + "surah:ayah, e.g. '2:255'.");
        }

        List<Map<String, Object>> covering = passages.covering(verse.key());
        List<Map<String, Object>> shown = new ArrayList<>();
        Set<String> held = new LinkedHashSet<>();
        int more = 0;
        for (String id : TAFSIRS.keySet()) {
            int count = 0;
            for (Map<String, Object> passage : covering) {
                if (!id.equals(passage.get("tafsir_slug"))) {
                    continue;
                }
                held.add(id);
                if (!tafsir.isEmpty() && !tafsir.equals(id)
                        || !language.isEmpty() && !language.equals(passage.get("language"))) {
                    continue;
                }
                if (count++ < PER_TAFSIR) {
                    shown.add(row(id, passage, verse.key(), tafsir.isEmpty() ? EXTRACT : ONE_TAFSIR));
                } else {
                    more++;
                }
            }
        }

        Map<String, Object> out = new LinkedHashMap<>();
        out.put("verse", Map.of("key", verse.key(), "arabic", verse.arabic(), "english", verse.english()));
        out.put("returned", shown.size());
        out.put("commentaries", shown);
        if (shown.isEmpty()) {
            out.put("note", held.isEmpty()
                    ? "None of the commentaries held here has a passage on " + verse.key() + ". That is a gap in "
                            + "this collection, not a sign that they pass over the verse."
                    : "Nothing matched those filters. Commentaries held on " + verse.key() + ": "
                            + String.join(", ", held) + ".");
        } else if (more > 0) {
            out.put("note", more + " further " + (more == 1 ? "passage" : "passages") + " on this verse not shown.");
        }
        return out;
    }

    private static Map<String, Object> row(String id, Map<String, Object> passage, String verseKey, int room) {
        Map<String, Object> row = new LinkedHashMap<>();
        row.put("id", id);
        row.put("tafsir", TAFSIRS.get(id));
        row.put("language", NarrationView.str(passage.get("language")));
        row.put("covers", TafsirPassages.covers(passage));
        String section = NarrationView.str(passage.get("section_title"));
        if (!section.isEmpty()) {
            row.put("section", section);
        }
        String text = NarrationView.str(passage.get("text"));
        int start = Math.min(TafsirPassages.startFor(passage, verseKey), text.length());
        int end = text.length();
        if (end - start > room) {
            int space = text.lastIndexOf(' ', start + room);
            end = space > start + room / 2 ? space : start + room;
        }
        row.put("extract", (start > 0 ? "… " : "") + text.substring(start, end) + (end < text.length() ? " …" : ""));
        String url = NarrationView.str(passage.get("source_url"));
        if (!url.isEmpty()) {
            row.put("url", url);
        }
        return row;
    }
}
