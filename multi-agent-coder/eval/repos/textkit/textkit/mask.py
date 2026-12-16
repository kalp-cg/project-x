"""Masking personal data for display in support tools."""


def mask_email(email: str) -> str:
    """Hide most of an email address."""
    local, sep, domain = email.partition("@")
    if not sep or not local or not domain:
        raise ValueError(f"not an email address: {email!r}")
    return local[:1] + "*" * (len(local) - 1) + "@" + domain


def mask_phone(phone: str) -> str:
    """Keep only the last four digits of a phone number."""
    digits = [c for c in phone if c.isdigit()]
    if len(digits) < 4:
        raise ValueError("phone number too short")
    return "*" * (len(digits) - 4) + "".join(digits[-4:])
