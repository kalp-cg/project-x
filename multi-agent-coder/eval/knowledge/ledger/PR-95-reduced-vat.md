# PR #95: reduced VAT rates

Issue: books and domestic energy were charged the standard 20% VAT.
Change: `REDUCED_RATES` in `ledger/vat.py`. Books and energy pay the reduced rate of 5%; food and
children's clothing are zero-rated (0%). Every other category pays the standard 20%. Category
names are matched case-insensitively.
