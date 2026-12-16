# PR #73: comments in .env files

Issue: `PORT=8080  # web server` loaded as "8080  # web server".
Discussion: not every `#` can start a comment, because passwords and URLs contain `#`.
Rule: `#` starts a comment only at the start of a line, or after whitespace in an unquoted value.
A `#` inside a value (`pa#ss`) is part of the value. Quoted values are taken literally, `#` included.
