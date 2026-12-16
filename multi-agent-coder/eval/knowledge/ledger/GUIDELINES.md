# ledger guidelines

## Rounding
All money is rounded with `ROUND_HALF_UP` to the cent, and only through
`ledger.rounding.round_money`. Never use `float`, never use banker's rounding
(`ROUND_HALF_EVEN`), and never call `quantize` directly elsewhere.

## Allocation
Splitting an amount must never create or lose a cent: the parts always sum to the total.
Leftover cents go one at a time to the parts with the largest remainders (largest
remainder method), ties broken by position.

## Invoices
Order of operations: subtotal, then discount, then tax on the *discounted* subtotal.
This follows the tax authority rule that tax applies to the price actually charged.

## Currencies
Combining two amounts in different currencies is always an error (`CurrencyMismatch`),
both in `Money` arithmetic and when building invoices. There is no implicit conversion.
Conversion happens only in `ledger.fx.convert`; a reverse rate `TO/FROM` is used by
dividing by it.

## Display
Amounts shown to people go through `ledger.format.format_money`: currency symbol, thousands
separators, two decimals. A negative amount puts the minus sign first, before the symbol:
`-$12.50`, `-€1,234.50`. Never `$-12.50` and never parentheses. Currencies without a symbol in
`format.SYMBOLS` are written with the code after the number: `-12.50 CHF`.

## Invoice numbers
`INV-<year>-<sequence>`, the sequence zero-padded to five digits (`INV-2026-00042`), so that
invoice numbers sort correctly as text in the archive. The sequence starts at 1 and restarts
every year.

## Late fees
1.5% of the invoice total for every started 30-day period after the due date, nothing within a
5-day grace period, and the total fee never exceeds 10% of the invoice total. These numbers live
in `ledger/policy.py` and nowhere else.

## Store credit
Store credit never makes an invoice negative and is never paid out. `apply_credit` returns what is
still due and the credit left over; unused credit stays on the customer's account.
