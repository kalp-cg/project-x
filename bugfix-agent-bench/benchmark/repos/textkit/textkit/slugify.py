"""URL slugs."""
import re
import unicodedata

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def slugify(text: str, sep: str = "-", max_length: int | None = None) -> str:
    """Make a URL-safe slug.

    Accents are folded to ASCII, everything else that is not a letter or
    digit becomes ``sep``. When ``max_length`` is given the slug is cut at
    a word boundary and never ends with ``sep``.
    """
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = _NON_ALNUM.sub(sep, folded.lower()).strip(sep)
    if max_length is not None and len(slug) > max_length:
        cut = slug[: max_length + 1]
        if sep in cut:
            cut = cut[: cut.rfind(sep)]
        else:
            cut = cut[:max_length]
        slug = cut.strip(sep)
    return slug
