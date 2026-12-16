from cachekit.stats import Counter


def test_ratio_without_lookups_is_zero():
    ratio = Counter().hit_ratio()
    assert ratio == 0.0 and isinstance(ratio, float)
