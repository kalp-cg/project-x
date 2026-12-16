from textkit.excerpt import excerpt


def test_short_text_unchanged():
    assert excerpt("Short  note.", 40) == "Short note."


def test_long_text_cut_at_word_with_ellipsis():
    out = excerpt("one two three four five six seven", 15)
    assert out == "one two three…" and len(out) <= 15
