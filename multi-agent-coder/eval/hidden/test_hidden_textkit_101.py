from textkit.mask import mask_email


def test_only_first_character_is_kept():
    assert mask_email("john.smith@example.com") == "j*********@example.com"
    assert mask_email("al@x.io") == "a*@x.io"
