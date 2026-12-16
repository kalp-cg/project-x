# confkit guidelines

## Environment overrides
Variables start with `APP_`. A double underscore separates nesting levels and a single
underscore is part of a key name: `APP_DB__PORT` sets `config["db"]["port"]`,
`APP_LOG_LEVEL` sets `config["log_level"]`. An override is converted to the type of the
value it replaces using `coerce.coerce_like`.

## Coercion
Booleans accept `1/0, true/false, yes/no, on/off`, case-insensitively, with surrounding
whitespace ignored; anything else is a `ValueError`. Check `bool` before `int`, because
`bool` is a subclass of `int` in Python. Lists are comma-separated; items are stripped and
empty items dropped.

## Merging
`deep_merge` never mutates its inputs; it returns a new dict. Nested dicts merge,
everything else (lists included) is replaced.

## Interpolation
Shell semantics: `${VAR:-default}` uses the default when VAR is unset *or empty*.
`${VAR}` with VAR unset raises `MissingVariable`. `$$` is a literal dollar sign.
