# datewise guidelines

## Calendar rules
Leap years follow the full Gregorian rule: divisible by 4, except centuries, except
centuries divisible by 400 (2000 is a leap year, 1900 and 2100 are not).
The weekend is Saturday and Sunday (`date.weekday()` 5 and 6). All weekend checks go
through `calendar_utils.is_weekend`.

## Business days
A business day is a weekday that is not in the given holidays.
`business_days_between(start, end)` counts the business days *after* `start` up to and
including `end`, so Friday to the following Monday is 1.

## Month arithmetic
Adding months clamps the day to the end of the target month (31 January + 1 month is
28 or 29 February). Never raise for a valid input date.

## Parsing
Parsers are strict: input that is not fully understood is a `ValueError`. Never drop
unrecognised characters silently.
