# PR #54: parse_duration rejects partial input

Issue: "1h30" parsed as one hour; a user lost 30 minutes of a schedule.
Fix: after matching all number+unit pairs, check that the matches cover the entire string;
otherwise raise ValueError. Regression test: tests/test_durations.py::test_parse_rejects_garbage.
