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

## Fiscal year
The fiscal year runs from 1 April to 31 March and is named after the calendar year in which it
starts: 1 April 2026 to 31 March 2027 is FY2026. Q1 is April to June, Q4 is January to March.

## Weeks
Week labels follow ISO 8601 (`2026-W51`): weeks start on Monday, and week 1 is the week that
contains the year's first Thursday, so days in early January can belong to the previous year's
last week. Never use `%U` or `%W`.

## Ages
Age is counted in completed years. Someone born on 29 February has their birthday on 1 March in
common years; this is the legal rule for age checks in every market we sell in.

## Billing anchors
Every billing date is computed from the subscription's original anchor date, never from the
previous billing date. A subscription anchored on the 31st is billed on the last day of shorter
months and on the 31st again in longer months.
