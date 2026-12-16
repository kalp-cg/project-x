"""Initials for avatars."""

PARTICLES = frozenset({"van", "von", "de", "da", "der", "di", "la", "le"})


def initials(name: str, limit: int = 3) -> str:
    """'Mary-Jane Watson' -> 'MJW'."""
    letters = []
    for word in name.split():
        if word.lower() in PARTICLES:
            continue
        letters += [part[0].upper() for part in word.split("-") if part]
    return "".join(letters[:limit])
