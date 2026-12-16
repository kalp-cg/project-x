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
