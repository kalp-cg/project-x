from ledger.format import invoice_number


def test_documented_format():
    assert invoice_number(2026, 42) == "INV-2026-00042"
    assert invoice_number(2026, 1) == "INV-2026-00001"


def test_numbers_sort_as_text():
    numbers = [invoice_number(2026, n) for n in (9, 10, 100, 9999)]
    assert sorted(numbers) == numbers
