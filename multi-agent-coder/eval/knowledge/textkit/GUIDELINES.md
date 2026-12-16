# textkit guidelines

## Length limits
Every function that takes a `limit`, `width` or `max_length` treats it as a hard maximum on
the returned text, including any suffix or separator it adds. Callers put the output into
database columns with that exact size.

## Slugs
Slugs are cut at a word boundary, never inside a word, and never start or end with the
separator. If the first word alone is longer than `max_length`, cut that word.

## Casing
Small words (articles, short prepositions and conjunctions) live in `textkit/constants.py`
in `SMALL_WORDS`, so every casing function shares one list. The first and the last word of a
title are always capitalized, even if they are small words. Acronyms (`HTTP`, `JSON`) are one
word when converting between camelCase and snake_case.

## Estimates
Time estimates round up: a reader never sees "0 min" for text that has words in it.
