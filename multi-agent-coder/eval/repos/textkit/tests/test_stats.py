from textkit import reading_time, word_count


def test_word_count_apostrophes():
    assert word_count("don't stop, won't stop") == 4


def test_reading_time_rounds_up():
    assert reading_time("word " * 201) == 2
    assert reading_time("word " * 10) == 1


def test_reading_time_empty():
    assert reading_time("") == 0
