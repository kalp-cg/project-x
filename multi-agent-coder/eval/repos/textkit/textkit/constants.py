"""Shared word lists."""

# Words kept lowercase by title_case unless they are the first or last word.
SMALL_WORDS = frozenset({
    "a", "an", "and", "as", "at", "but", "by", "for", "in",
    "nor", "of", "on", "or", "so", "the", "to", "up", "yet",
})

# Plurals that do not follow the "add s/es" rule; used by plural.pluralize.
IRREGULAR_PLURALS = {
    "child": "children",
    "mouse": "mice",
    "person": "people",
    "tooth": "teeth",
}
