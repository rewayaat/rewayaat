"""English «names» that name no one off the page they stood on.

The extraction and the translators' chains both filed words for a man among his names: «his
father» on fifty men, «The biographee», «The person in question», «their mawla». A reader saw
them under «Also named», and a search for them found fifty strangers. The Arabic ones were
always dropped (`RELATIVE_ONLY`); these are their English.
"""
import re

_KIN = (r"(?:(?:maternal|paternal|elder|younger|full|half) )?(?:grand)?(?:father|mother|son|daughter|"
        r"brother|sister|uncle|aunt|nephew|cousin|wife|husband)s?")
_RANK = r"(?:shaykh|sheikh|teacher|master|leader|companion|mawla|client|freedman|servant|jurist shaykh)s?"
_WHOSE = r"(?:his|her|my|our|their)"
_WORDS_FOR_HIM = (r"(?:the )?(?:above-?)?(?:translated|biographied|biographed|mentioned|named|titled|entitled|subject)"
                  r"(?: (?:one|person|man|narrator|biographee|title))?")
#: the whole value is a word for him
NAMELESS = re.compile(
    rf"(?:{_WHOSE} (?:{_KIN}|{_RANK})(?: and {_WHOSE} (?:{_KIN}|{_RANK}))*|{_WORDS_FOR_HIM}|"
    r"(?:the )?(?:biographee|biographer|translator|person in question|subject person|one titled)|"
    r"the (?:man|student|two)|he|him)", re.I)
#: «His father Kalib al-Saydawi», «Our Shaykh Muhammad ibn al-Hasan»: the name after it is his
_BEFORE = re.compile(rf"{_WHOSE} (?:{_KIN}|{_RANK}),? (?=\S)", re.I)
#: «Ahmad his son», «Abu Ja'far, from his father»
_AFTER = re.compile(rf",? (?:from )?{_WHOSE} {_KIN}$", re.I)


def his_name(value):
    """The name in an English value, or None where it holds none."""
    value = " ".join((value or "").split())
    if not value or NAMELESS.fullmatch(value):
        return None
    name, before = value, _BEFORE.match(value)
    if before and re.match(r"[^a-z]|al-", value[before.end():]):
        name = value[before.end():]
    name = _AFTER.sub("", name)
    # «Ahmad his son» leaves a bare «Ahmad», which names him no better
    return name if name == value or len(name.split()) > 1 else None


def drop(doc):
    """Take the nameless values off a page's names and its searched forms; how many went."""
    listed = doc.get("names_en") or []
    kept = sorted({n for n in map(his_name, listed) if n})
    gone = {n.lower() for n in listed if n not in kept}
    if not gone and len(kept) == len(listed):
        return 0
    doc["names_en"] = kept
    doc["normalized_en"] = sorted(({n for n in doc.get("normalized_en") or [] if n not in gone}
                                   | {n.lower() for n in kept}) - {""})
    return len(gone)
