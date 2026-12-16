# PR #87: allocate() distributes leftover cents

Issue: splitting 10.00 three ways produced 3.33 + 3.33 + 3.33.
Fix: compute parts in integer cents, floor each share, then hand out the leftover cents to
the largest remainders. Regression test: tests/test_rounding.py::test_allocate_sums_exactly.
