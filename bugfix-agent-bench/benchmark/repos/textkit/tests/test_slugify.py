from textkit import slugify


def test_basic():
    assert slugify("Hello, World!") == "hello-world"


def test_accents_folded():
    assert slugify("Crème Brûlée") == "creme-brulee"


def test_custom_separator():
    assert slugify("a b c", sep="_") == "a_b_c"


def test_max_length_cuts_at_word_boundary():
    assert slugify("the quick brown fox", max_length=12) == "the-quick"


def test_max_length_never_ends_with_separator():
    slug = slugify("abc def ghi", max_length=8)
    assert slug == "abc-def"
    assert not slug.endswith("-")
