"""An Imam our reading proposed stays only where the entry's own words put the man with him."""
from imams_said import said


def held(text, proposed, book="khoei"):
    return {k: v["how"] for k, v in said([{"source_key": f"{book}:1", "text_ar": text}], proposed).items()}


def test_he_narrated_from_the_imam_himself():
    assert held("رفيد: روى عن أبي عبد الله عليه السلام، وروى عنه حماد.", {6, 7}) == {6: "narrated"}
    assert held("عبد الملك: روى عن أبي عبد الله، وأبي الحسن موسى، عليهما السلام.", {6, 7}) == {
        6: "narrated", 7: "narrated"}


def test_a_name_two_imams_share_is_left_open():
    assert held("إسماعيل بن سهل: روى عن أبي جعفر عليه السلام، وعن بريد.", {5}) == {}
    assert held("عيسى: روى عن أبي جعفر الثاني عليه السلام.", {9}) == {9: "narrated"}


def test_a_chain_through_someone_else_is_not_his():
    assert held("أبان الأزرق: روى عن رجل، عن أبي عبد الله عليه السلام.", {6}) == {}
    assert held("محمد بن الهيثم، ثقة، روى أبوه عن أبي عبد الله عليه السلام.", {6}) == {}
    assert held("داود الجصاص: روى عن عذافر عن أبي عبد الله عليه السلام.", {6}) == {}


def test_a_chapter_named_in_words_or_letters():
    assert held("رفيد: من أصحاب الباقر عليه السلام", {5}) == {5: "listed"}
    assert held("كامل صاحب السابري (قر. ق)", {5, 6}, "ardabili") == {5: "listed", 6: "listed"}
    assert held("كامل (قر. ق)", {5, 6}, "khoei") == {}


def test_said_of_him_not_in_a_story():
    assert held("بدر: عد من المستشهدين بين يدي الحسين عليه السلام", {3}) == {3: "with"}
    assert held("علي الزراري. كان له إتصال بصاحب الامر عليه السلام", {12}) == {12: "with"}
    assert held("سهل بن الحارث: روى عن دلهاث مولى الرضا عليه السلام", {8}) == {}


def test_the_reading_must_propose_him():
    assert held("رفيد: روى عن أبي عبد الله عليه السلام.", set()) == {}
