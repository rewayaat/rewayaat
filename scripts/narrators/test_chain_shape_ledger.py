import chain_shape_ledger as ledger


def test_a_reading_replaces_the_rules_only_on_the_same_text():
    chain = "سهل وعلي عن أبيه عن ابن محبوب في الصلاة"
    spans = [[chain.index(w), chain.index(w) + len(w)] for w in ("سهل", "علي", "أبيه", "ابن محبوب", "الصلاة")]
    decision = {"steps": spans, "to": [[3], [2], [3], [], []], "not_men": [4], "chain": chain,
                "by": "two readers", "confidence": "sure"}
    got = ledger.as_read(decision, chain)
    assert got["to"] == [[3], [2], [3], []] and got["form"] == "branched" and got["text"] == [spans[4]]
    assert ledger.as_read(decision, chain + " قال") is None
    assert ledger.as_read({**decision, "to": None}, chain) is None


def test_a_chain_with_no_words_of_its_own_is_found():
    assert ledger.hidden("عنه عن فضالة عن ابن سنان عن أبي عبد الله عليه السلام مثله")
    assert not ledger.hidden("وقال عليه السلام: لا يقع ظهار عن طلاق ولا طلاق عن ظهار")
