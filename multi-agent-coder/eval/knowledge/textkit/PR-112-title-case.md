# PR #112: title_case keeps "of" lowercase

Issue: "The Lord Of The Rings" was produced from "the lord of the rings".
Cause: "of" was missing from SMALL_WORDS in constants.py.
Fix: added it to the shared list instead of special-casing it in case.py, so camel/snake
helpers and title_case stay consistent. Added tests/test_case.py::test_title_case_small_words.
