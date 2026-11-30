"""Turn a transcribed ingredient block into individual ingredient names."""
from __future__ import annotations

import re
import unicodedata

_HEAD = re.compile(r"(?is)^\W*(?:ingredients?|inci|ingr[eé]dients?|zutaten|composition)\s*[:：\-]\s*")
_OPT = re.compile(r"(?i)\s*(?:\(\s*\+\s*/\s*-\s*\)|\+\s*/\s*-|\bmay\s+contain\b|\bpeut\s+contenir\b)\s*:?\s*")
_TAIL = re.compile(r"(?is)\b(?:directions?|warnings?|how to use|manufactured|distributed by|made in|best before)\b.*$")
_SEPS = ",;•·|"


def _split_top_level(text: str) -> list[str]:
    """Split on separators that are not inside brackets and not a comma between digits (1,2-Hexanediol)."""
    parts, buf, depth = [], [], 0
    for i, ch in enumerate(text):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        is_sep = ch in _SEPS and depth == 0
        if is_sep and ch == "," and 0 < i < len(text) - 1 and text[i - 1].isdigit() and text[i + 1].isdigit():
            is_sep = False
        if is_sep:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return parts


def _clean(item: str) -> str:
    item = item.replace("*", "")
    item = re.sub(r"\s*\d+(?:[.,]\d+)?\s*%\s*$", "", item)   # "Niacinamide 5%"
    item = re.sub(r"^(?:and|et|und)\s+", "", item.strip(), flags=re.I)
    item = re.sub(r"\s+", " ", item).strip(" .:-\t")
    return item


def split_label(text: str) -> tuple[list[str], list[str]]:
    """Return (main_ingredients, optional_ingredients) from a label transcription."""
    text = unicodedata.normalize("NFKC", text or "")
    text = re.sub(r"(?<=\w)-\s*\n\s*(?=[a-z])", "", text)    # hyphenated line wrap
    text = re.sub(r"\s*[\r\n]+\s*", " ", text)
    text = _HEAD.sub("", text.strip())
    text = _TAIL.sub("", text)
    m = _OPT.search(text)
    main_txt, opt_txt = (text[: m.start()], text[m.end():]) if m else (text, "")
    clean = lambda t: [c for c in (_clean(p) for p in _split_top_level(t)) if c]
    return clean(main_txt), clean(opt_txt)


def split_ingredients(text: str) -> list[str]:
    """Main ingredient list only (optional 'may contain' items excluded)."""
    return split_label(text)[0]
