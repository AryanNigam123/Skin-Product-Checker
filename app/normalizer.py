"""Map raw ingredient strings to canonical IDs: exact -> alias -> fuzzy -> unmatched."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from rapidfuzz import fuzz, process

from .config import settings
from .knowledge import KnowledgeBase
from .models import Item
from .text import fold


@dataclass
class Match:
    id: Optional[str]
    method: str          # exact | fuzzy | ambiguous | unmatched
    score: float = 0.0
    candidate: str = ""


class Normalizer:
    def __init__(self, kb: KnowledgeBase, threshold: int | None = None):
        self.kb = kb
        self.threshold = threshold if threshold is not None else settings.fuzzy_threshold
        self.alias: dict[str, str] = {}
        for ing in kb.ingredients.values():
            for n in [ing["inci"], ing["id"].replace("_", " "), *ing["aliases"]]:
                self.alias[fold(n)] = ing["id"]
        self.keys = list(self.alias)

    @staticmethod
    def candidates(raw: str) -> list[str]:
        """Variants of a raw string: full text, without parentheses, bracket contents, slash parts."""
        c = [raw, re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", raw), *re.findall(r"[(\[]([^)\]]*)[)\]]", raw)]
        for s in list(c):
            if "/" in s:
                c += s.split("/")
        seen, out = set(), []
        for s in c:
            f = fold(s)
            if f and f not in seen:
                seen.add(f)
                out.append(f)
        return out

    def match(self, raw: str) -> Match:
        cands = self.candidates(raw)
        for c in cands:
            if c in self.alias:
                return Match(self.alias[c], "exact", 100.0, c)
        best: list[tuple[str, float, str]] = []
        for c in cands:
            if len(c) < 5:        # short strings fuzzy-match far too easily
                continue
            for key, score, _ in process.extract(c, self.keys, scorer=fuzz.ratio, limit=3, score_cutoff=self.threshold):
                best.append((self.alias[key], score, c))
        if not best:
            return Match(None, "unmatched")
        best.sort(key=lambda x: -x[1])
        top = best[0]
        rivals = {b[0] for b in best if b[0] != top[0] and b[1] >= top[1] - 3}
        if rivals:                # two different ingredients look equally likely -> don't guess
            return Match(None, "ambiguous", top[1], top[2])
        return Match(top[0], "fuzzy", top[1], top[2])

    def to_item(self, raw: str, optional: bool = False) -> Item:
        m = self.match(raw)
        return Item(raw=raw, id=m.id, inci=self.kb.name(m.id) if m.id else None,
                    method=m.method, score=m.score, optional=optional)
