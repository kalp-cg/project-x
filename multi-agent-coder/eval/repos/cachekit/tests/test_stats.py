from cachekit.stats import Counter


def test_ratio_after_lookups():
    c = Counter()
    for hit in (True, True, False, True):
        c.record(hit)
    assert c.hit_ratio() == 0.75
