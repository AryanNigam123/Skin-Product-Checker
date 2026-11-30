import re
import unicodedata


def fold(s: str) -> str:
    """Lowercase, strip accents, turn punctuation into spaces, collapse whitespace."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return s.strip()
