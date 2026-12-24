"""Each English link covers the whole name, kunya and all."""
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chain_links_en as en  # noqa: E402


def linked(chain, *names):
    mentions = [{"text": text, "kind": kind, "outcome": "one", "person_id": person, "start": 0, "end": 0}
                for text, kind, person in names]
    return [link["t"] for link in
            en.link_chain(chain, en.slots(chain), mentions, en.AGREE, defaultdict(str), Counter())]


def test_a_kunya_of_three_words_keeps_its_abu():
    assert linked("From Ṣafwān, from Abū ʿAbd Allāh (ʿa), who said", ("صفوان", "name", "n1"),
                  ("أبي عبد الله", "imam", "i06")) == ["Ṣafwān", "Abū ʿAbd Allāh"]
    assert linked("From Abu Abd Allah (a.s.), who said", ("أبي عبد الله", "imam", "i06")) == ["Abu Abd Allah"]


def test_a_relation_before_a_name_is_still_taken_off():
    assert linked("From his father Jaʿfar b. Muḥammad, who said",
                  ("أبيه جعفر بن محمد", "name", "i06")) == ["Jaʿfar b. Muḥammad"]
