"""A page's heading is the name a book files a man under, not the lineage an entry opens on."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from index_people import english_for_heading, short_heading  # noqa: E402
import transliterate  # noqa: E402

TABLE = transliterate.load()

# al-Najāshī 787, cut after eight links; the real entry runs to ʿAdnān.
ADHINAH = ("عمر بن محمد بن عبد الرحمن بن أذينة بن سلمة بن الحارث بن خالد "
           "بن عائذ بن سعد بن ثعلبة")
ADHINAH_HEADINGS = ["ابن أذينة", "ابن أذينة البصري", "عمر بن أذينة",
                    "عمر بن محمد بن عبد الرحمن بن أذينة"]


def test_a_lineage_gives_way_to_the_name_the_books_cite():
    assert short_heading(ADHINAH, ADHINAH_HEADINGS) == "عمر بن أذينة"


def test_a_name_of_a_names_length_is_left_alone():
    name = "إبراهيم بن سليمان بن عبد الله"
    assert short_heading(name, ["إبراهيم"]) == name


def test_the_fullest_heading_that_fits_wins_over_the_shortest():
    """Two men are «إسماعيل بن محمد»; only the longer heading tells them apart."""
    long_name = "إسماعيل بن محمد بن إسحاق بن جعفر بن محمد بن علي بن الحسين"
    headings = ["إسماعيل بن محمد", "إسماعيل بن محمد بن إسحاق",
                "إسماعيل بن محمد بن إسحاق بن جعفر"]
    assert short_heading(long_name, headings) == "إسماعيل بن محمد بن إسحاق بن جعفر"


def test_a_heading_adding_a_nisba_the_nasab_lacks_is_not_promoted():
    assert short_heading(ADHINAH, ["عمر بن أذينة الكوفي"]) == ADHINAH


def test_a_heading_under_another_ism_is_not_his_short_name():
    assert short_heading(ADHINAH, ["محمد بن عبد الرحمن بن أذينة"]) == ADHINAH


def test_a_bare_house_name_is_not_enough():
    assert short_heading(ADHINAH, ["ابن أذينة"]) == ADHINAH


def test_no_heading_qualifying_leaves_the_lineage_rather_than_cutting_it():
    assert short_heading(ADHINAH, []) == ADHINAH


def test_prose_in_a_heading_disqualifies_it():
    headings = ["عمر بن أذينة وسبب خروجه إلى الموضع الذي"]
    assert short_heading(ADHINAH, headings) == ADHINAH


def test_a_books_own_spelling_is_preferred_to_ours():
    # the book drops the ʿayn mark; folded, it is our spelling, and the book's own is kept
    english, made = english_for_heading("عمر بن أذينة",
                                        ["Umar ibn Udhayna", "Ibn Adina"], TABLE)
    assert english == "Umar ibn Udhayna"
    assert made is False


def test_we_spell_it_ourselves_when_no_book_did():
    english, made = english_for_heading("عمر بن أذينة", ["Ibn Adina"], TABLE)
    assert english == "Umar ibn 'Udhayna"
    assert made is True


def test_al_khoei_s_nisba_after_the_colon_is_his_heading():
    """«عمرو بن شمر: اليماني:» is a second man, told from al-Juʿfī by the nisba alone."""
    from index_people import khoei_nisba
    entry = {"book": "khoei", "heading_ar": "عمرو بن شمر",
             "text_ar": "عمرو بن شمر: اليماني: يرفع الحديث إلى علي عليه السلام"}
    assert khoei_nisba(entry) == ["اليماني"]
    entry = {"book": "khoei", "heading_ar": "إبراهيم بن سليمان القطيفي",
             "text_ar": "إبراهيم بن سليمان القطيفي: الشيخ: فاضل، عالم"}
    assert khoei_nisba(entry) == []
    entry = {"book": "khoei", "heading_ar": "أبو الحسين بن الشيبة",
             "text_ar": "أبو الحسين بن الشيبة: العلوي، الزيدي المذهب: ذكره النجاشي"}
    assert khoei_nisba(entry) == ["العلوي"]


def test_shimr_is_spelled_shimr():
    assert transliterate.respell("عمرو بن شمر", "Amr ibn Shumar") == "Amr ibn Shimr"
    assert transliterate.respell("أبو شمر بن أبرهة بن الصباح", "Abu Shamar") == "Abu Shamar"


# ── Run-on headings: the name with the entry's text cut off it ──────────────────────────
from index_people import name_only  # noqa: E402


def test_a_citation_is_cut_off_al_ardabilis_heading():
    """n035229 was published as this whole line, slug and all."""
    assert name_only("يحيى بن حبيب في الكافي عدة من أصحابنا عن سهل بن زياد عن أحمد بن عيسى"
                     ) == "يحيى بن حبيب"


def test_the_man_who_reports_from_him_is_cut_off_with_the_chain():
    assert name_only("سوادة القطان الحسن بن علي بن فضال عنه عن أبي الحسن الرضا عليه السلام في"
                     ) == "سوادة القطان"
    assert name_only("أبو بكر بن عبد الله الأشعري عبد المطلب بن زياد عنه عن أبي عبد الله"
                     ) == "أبو بكر بن عبد الله الأشعري"
    assert name_only("شرحبيل الكندي ابن مسكان عنه عن أبي عبد الله عليه السلام في") == "شرحبيل الكندي"


def test_a_name_repeated_after_an_is_where_the_subject_ends():
    assert name_only("يحيى الحذا زكريا الخزاز عن يحيى الحذا") == "يحيى الحذا"
    assert name_only("على بن عبد الله البجلي عمرو بن سعيد عن علي بن عبد الله عن أبي الحسن"
                     ) == "على بن عبد الله البجلي"


def test_a_reporter_named_after_anhu_is_not_the_subjects_name():
    assert name_only("محمد بن الحسين بن هارون الكندي الطحان الكوفي أبو جعفر عنه التلعكبري"
                     ) == "محمد بن الحسين بن هارون الكندي الطحان الكوفي أبو جعفر"


def test_a_report_leaves_a_one_word_name():
    assert name_only("واصل قال الكشي قال محمد بن مسعود حدثني أبو على المحمودي") == "واصل"


def test_a_describing_phrase_on_a_one_word_name_stays():
    assert name_only("إسحاق صاحب الحيتان") == "إسحاق صاحب الحيتان"
    assert name_only("يحيى أخو آدم") == "يحيى أخو آدم"


def test_the_later_books_praise_is_cut_off():
    assert name_only("مصطفى بن الحسن الحسيني التفرشي السيد الاجل جليل القدر رفيع الشأن"
                     ) == "مصطفى بن الحسن الحسيني التفرشي"


def test_the_printed_pages_marks_are_dropped_not_cut_at():
    assert name_only("سليمان بن المتوكل الغزال الكناسي - الكوفي") == "سليمان بن المتوكل الغزال الكناسي الكوفي"
    assert name_only("عبد الملك بن ms0871 المعافى") == "عبد الملك بن المعافى"


def test_a_variant_reading_in_quotation_marks_is_dropped():
    assert name_only('أحمر " أحمد " بن معاوية') == "أحمر بن معاوية"


def test_the_salutation_inside_a_name_is_not_prose():
    name = "أبو رافع مولى رسول اللّه صلّى اللّه عليه و آله و سلم"
    assert name_only(name).startswith("أبو رافع مولى رسول اللّه صلّى اللّه عليه و آله")


def test_a_compound_ism_is_not_prose():
    assert name_only("عبد الجليل بن أبي الحسين القزويني الشيخ الواعظ").startswith("عبد الجليل بن")


def test_a_long_lineage_is_left_alone():
    name = "سلامة بن محمد بن إسماعيل بن عبد الله بن موسى بن أبي الاكرم"
    assert name_only(name) == name


def test_an_aside_between_dashes_is_dropped_and_the_nisba_after_it_kept():
    assert name_only("علي بن أبي حمزة - واسم أبي حمزة سالم - البطائني أبو الحسن"
                     ) == "علي بن أبي حمزة البطائني أبو الحسن"


def test_a_dash_before_a_name_is_only_a_line_break():
    name = "جعفر بن محمد بن علي بن - الحسين بن علي بن أبي طالب"
    assert name_only(name) == name.replace(" -", "")


def test_al_khoei_s_name_after_the_colon_is_his_heading():
    """«علي بن إبراهيم: ابن مهزيار:» is Ibn Mahziyar, not the seventh bare «علي بن إبراهيم»."""
    from index_people import khoei_lineage
    def entry(heading, text):
        return {"book": "khoei", "heading_ar": heading, "text_ar": text}
    assert khoei_lineage(entry("علي بن إبراهيم", "علي بن إبراهيم: ابن مهزيار: روى الشيخ عن جماعة")) \
        == "علي بن إبراهيم بن مهزيار"
    assert khoei_lineage(entry("علي بن إبراهيم",
                               "علي بن إبراهيم: ابن إسحاق الطالقاني: من مشايخ الصدوق")) \
        == "علي بن إبراهيم بن إسحاق الطالقاني"
    # an honorific is not part of his name, and a comma ends it as a colon does
    assert khoei_lineage(entry("علي بن إبراهيم",
                               "علي بن إبراهيم: ابن موسى بن جعفر عليهما السلام، يأتي ذكره")) \
        == "علي بن إبراهيم بن موسى بن جعفر"
    # the book's variant readings are dropped from the heading
    assert khoei_lineage(entry("حميد بن حماد",
                               "حميد بن حماد: ابن حورا (حوزا) (حواد) التميمي الكوفي: روى")) \
        == "حميد بن حماد بن حورا التميمي الكوفي"
    # how he is related to another man stays as the book writes it
    assert khoei_lineage(entry("عبادة بن الصامت", "عبادة بن الصامت: ابن أخي أبي ذر: من أصحاب")) \
        == "عبادة بن الصامت ابن أخي أبي ذر"
    # not his book, not his heading, no «ابن» after the colon: nothing to add
    assert khoei_lineage({"book": "tusi", "heading_ar": "علي بن إبراهيم",
                          "text_ar": "علي بن إبراهيم: ابن مهزيار:"}) is None
    assert khoei_lineage(entry("علي بن إبراهيم", "علي بن محمد: ابن مهزيار:")) is None
    assert khoei_lineage(entry("علي بن إبراهيم", "علي بن إبراهيم: روى عن أبي بصير")) is None


def test_a_shared_short_heading_is_lengthened_along_his_own_lineage():
    """Al-Jawwānī was the fifth page headed «علي بن إبراهيم»; his lineage tells him apart."""
    from index_people import tell_apart_shared_headings
    jawwani = {"person_id": "n000713", "display_ar": "علي بن إبراهيم", "display_en": "Ali ibn Ibrahim",
               "nasab_ar": "علي بن إبراهيم بن محمد بن الحسن بن محمد بن عبيدالله بن الحسين",
               "blurb": "Ali ibn Ibrahim was reliable.", "blurb_ar": "علي بن إبراهيم ثقة."}
    stub = {"person_id": "n038175", "display_ar": "علي بن إبراهيم", "display_en": "Ali ibn Ibrahim"}
    other = {"person_id": "n000900", "display_ar": "علي بن إبراهيم بن محمد",
             "display_en": "Ali ibn Ibrahim ibn Muhammad"}
    assert tell_apart_shared_headings([jawwani, stub, other]) == 1
    # one link more is still another page's heading, so two
    assert jawwani["display_ar"] == "علي بن إبراهيم بن محمد بن الحسن"
    assert jawwani["blurb_ar"].startswith("علي بن إبراهيم بن محمد بن الحسن ")
    assert jawwani["blurb"].startswith(jawwani["display_en"] + " ")
    # a page whose heading is all the books give him keeps it
    assert stub["display_ar"] == "علي بن إبراهيم"


def test_a_book_s_title_is_not_its_author_s_name():
    from index_people import a_books_title
    texts = ['رأيت كتابا فيه عبر ومواعظ، وترجمته مسائل التلميذ وتصنيفه عن جعفر بن محمد، وتحت '
             'الترجمة بخط الحسين بن أحمد بن شيبان القزويني: التلميذ حماد بن عيسى، وهذا الكتاب له',
             'وترجمته: " مسائل التلميذ وتصنيفه " عن جعفر بن محمد']
    assert a_books_title("التلميذ", texts)
    # a name the entry also uses as his name is his
    assert not a_books_title("الجهني", ["حماد بن عيسى الجهني، له كتاب الجهني"])
    assert not a_books_title("غريق الجحفة", ["وكان غريق الجحفة"])
    # the author's name after «كتاب» or «تصنيف» is a name
    assert not a_books_title("سليم بن قيس العامري", ["هذا نسخة كتاب سليم بن قيس العامري ثم الهلالي"])
    assert not a_books_title("يونس مولى آل يقطين", ["فقلت: تصنيف يونس مولى آل يقطين"])


def test_al_kashshi_s_chapter_head_is_cut_back_to_the_man():
    from index_people import name_only
    assert name_only("حماد بن عيسى الجهني البصري ودعوة أبى الحسن") == "حماد بن عيسى الجهني البصري"
    assert name_only("علي بن يقطين واخوته") == "علي بن يقطين"
    assert name_only("جميل بن دراج وغيره") == "جميل بن دراج"
