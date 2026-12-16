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

## Logging config
A config goes through `redact.redact` before it is logged. The value of every key whose name
contains `password`, `secret`, `token` or `key` (case-insensitive, so `api_key` and
`Refresh_Token` count) becomes `***`, at any depth of nesting.

## Sizes
`KB`, `MB` and `GB` are binary: 1 KB = 1024 bytes, 1 MB = 1024² bytes, 1 GB = 1024³ bytes, as in
nginx and the JVM. Never SI (1000) multiples, so a limit means the same in our app and in nginx.

## Precedence
Config sources, from lowest to highest priority: defaults, the profile file, environment
variables, command-line flags. A later source wins; nested dicts are merged with `deep_merge`.

## Validation
`validate` reports every problem at once: one `ConfigError` whose `problems` list has one entry
per problem, in schema order. Never stop at the first problem.
