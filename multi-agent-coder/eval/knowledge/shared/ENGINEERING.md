# Engineering handbook

## Bug fixes
Fix the root cause, not the symptom. Keep the change as small as the fix allows and keep the
existing code style. Do not reformat code you did not need to touch.

## Tests
Every bug fix adds a regression test that fails before the fix and passes after it. Put it in
`tests/`, in the test file for the module you changed, or in a new file named
`tests/test_regression_<topic>.py`. Never weaken or delete an existing test to make a fix pass.

## Public API
Do not change public function signatures or exported names in a bug fix. If a fix seems to need
an API change, say so in the pull request instead of making it.

## Dependencies
No new third-party dependencies in a bug fix. Everything here runs on the standard library.

## Reviews
A reviewer approves a change only if (1) it addresses the issue as written, (2) the failing
tests pass and nothing else broke, (3) it follows the module's guidelines, and (4) it adds a
regression test.

## Personal data
Personal data shown in support tools is masked. An email address keeps only the first character of
the part before `@`, then one `*` per hidden character, then the full domain
(`j*********@example.com`). A phone number keeps only its last four digits.

## Dates in customer-facing text
Dates in emails and in the UI are written `5 Dec 2026`: the day without a leading zero, the
three-letter English month, the four-digit year. Never all-numeric dates; 05/12/2026 is a
different day in different countries.
