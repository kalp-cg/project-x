from textkit.excerpt import excerpt


def test_ends_at_last_full_sentence_that_fits():
    text = "Prices rose again in May. The central bank said on Tuesday that it would wait."
    assert excerpt(text, 40) == "Prices rose again in May."


def test_no_sentence_fits_falls_back_to_words():
    out = excerpt("one two three four five six seven", 15)
    assert out == "one two three…"
