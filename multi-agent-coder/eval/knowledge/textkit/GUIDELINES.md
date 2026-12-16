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

## Plurals
Counted nouns go through `plural.pluralize`. Zero is plural ("0 items", "0 people"); only exactly
one is singular. Irregular plurals (person → people, child → children) live in
`IRREGULAR_PLURALS` in `textkit/constants.py`; never special-case a word inside a function.

## Initials
Initials are the first letter of each part of a name, upper-case, at most three letters. Each part
of a hyphenated name counts ("Mary-Jane Watson" → "MJW"). Name particles are skipped: van, von,
de, da, der, di, la, le ("Ludwig van Beethoven" → "LB").

## Excerpts
A preview ends after the last complete sentence that fits within the limit. Only when not even the
first sentence fits is the text cut at a word boundary with "…"; the ellipsis counts toward the
limit.

## Whitespace
Non-breaking spaces (U+00A0) are deliberate: they keep prices, units and initials together on one
line. `normalize_whitespace` keeps them exactly as they are and turns every other run of whitespace
into one normal space.
