from textkit.initials import initials


def test_particles_are_skipped():
    assert initials("Ludwig van Beethoven") == "LB"
    assert initials("Leonardo da Vinci") == "LV"
    assert initials("Charles de Gaulle") == "CG"


def test_hyphenated_names_still_work():
    assert initials("Mary-Jane Watson") == "MJW"
