import pytest

from textkit.mask import mask_email, mask_phone


def test_mask_email_keeps_domain():
    assert mask_email("john.smith@example.com").endswith("@example.com")


def test_mask_email_rejects_non_addresses():
    with pytest.raises(ValueError):
        mask_email("not-an-email")


def test_mask_phone_keeps_last_four():
    assert mask_phone("+44 20 7946 0958") == "********0958"
