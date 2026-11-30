"""Deterministic rule engine. Code decides every flag; the LLM only explains them afterwards."""
from __future__ import annotations

from .knowledge import KnowledgeBase
from .models import SEVERITY_ORDER, Flag, Item, Profile
from .normalizer import Normalizer
from .text import fold


class RuleEngine:
    def __init__(self, kb: KnowledgeBase, normalizer: Normalizer):
        self.kb = kb
        self.normalizer = normalizer

    # ---------- helpers ----------
    def _by_category(self, ids: list[str]) -> dict[str, list[str]]:
        cats: dict[str, list[str]] = {}
        for i in ids:
            for c in self.kb.categories(i):
                cats.setdefault(c, []).append(i)
        return cats

    def _names(self, ids: list[str]) -> str:
        return ", ".join(self.kb.name(i) for i in ids)

    def _flag(self, rule: dict, ids: list[str], message: str, scope="product", items: list[str] | None = None) -> Flag:
        ids = list(dict.fromkeys(ids))
        return Flag(rule_id=rule["id"], kind=rule["type"], severity=rule["severity"], title=rule["title"],
                    item_ids=ids, items=items or [self.kb.name(i) for i in ids], message=message,
                    source_ids=[rule["source"]], scope=scope)

    # ---------- evaluation ----------
    def evaluate(self, items: list[Item], profile: Profile | None = None) -> tuple[list[Flag], list[Flag]]:
        """Return (valid_flags, dropped_flags). A flag without a resolving source is always dropped."""
        profile = profile or Profile()
        ids = list(dict.fromkeys(i.id for i in items if i.id))
        cats = self._by_category(ids)
        flags: list[Flag] = []
        tags = profile.tags()
        for r in self.kb.rules:
            t = r["type"]
            if t == "no_layer" and r["a"] in cats and r["b"] in cats:
                a, b = cats[r["a"]], cats[r["b"]]
                if set(a) == set(b) and len(set(a)) == 1:
                    continue  # one ingredient can't conflict with itself
                flags.append(self._flag(r, a + b, r["message"].format(a=self._names(a), b=self._names(b))))
            elif t == "notice" and r["category"] in cats:
                for i in cats[r["category"]]:
                    flags.append(self._flag(r, [i], r["message"].format(items=self.kb.name(i))))
            elif t == "profile" and tags & set(r["when"]):
                hit = list(dict.fromkeys(i for c in r["categories"] for i in cats.get(c, [])))
                for i in hit:
                    flags.append(self._flag(r, [i], r["message"].format(items=self.kb.name(i))))
        flags += self._user_allergy(items, profile)
        return self._validate(flags)

    def _user_allergy(self, items: list[Item], profile: Profile) -> list[Flag]:
        rule = next((r for r in self.kb.rules if r["type"] == "user_allergy"), None)
        out: list[Flag] = []
        if not rule:
            return out
        for term in profile.allergies:
            t = fold(term)
            if not t:
                continue
            hits: list[Item] = []
            groups = self.kb.category_groups.get(t)
            if groups:
                hits += [i for i in items if i.id and set(self.kb.categories(i.id)) & set(groups)]
            else:
                m = self.normalizer.match(term)
                if m.id:
                    hits += [i for i in items if i.id == m.id]
            if len(t) >= 4:       # free-text fallback also covers unmatched ingredients
                hits += [i for i in items if t in fold(i.raw)]
            uniq = {(i.id or i.raw): i for i in hits}
            if uniq:
                names = ", ".join(i.display for i in uniq.values())
                f = self._flag(rule, [i.id for i in uniq.values() if i.id],
                               rule["message"].format(term=term, items=names),
                               items=[i.display for i in uniq.values()])
                f.title = f"Matches your declared allergy: {term}"
                out.append(f)
        return out

    def cross_flags(self, ids_a: list[str], ids_b: list[str]) -> tuple[list[Flag], list[Flag]]:
        """Layering conflicts that only arise because two *different* products are combined."""
        ca, cb = self._by_category(ids_a), self._by_category(ids_b)
        flags: list[Flag] = []
        for r in self.kb.rules:
            if r["type"] != "no_layer":
                continue
            hits: list[str] = []
            for x, y in ((ca, cb), (cb, ca)):
                if r["a"] in x and r["b"] in y:
                    a, b = x[r["a"]], y[r["b"]]
                    if set(a) != set(b):
                        hits += a + b
            if hits:
                a_names = self._names(list(dict.fromkeys(i for c in (ca, cb) for i in c.get(r["a"], []))))
                b_names = self._names(list(dict.fromkeys(i for c in (ca, cb) for i in c.get(r["b"], []))))
                flags.append(self._flag(r, hits, r["message"].format(a=a_names, b=b_names), scope="cross"))
        return self._validate(flags)

    def _validate(self, flags: list[Flag]) -> tuple[list[Flag], list[Flag]]:
        ok, dropped = [], []
        seen = set()
        for f in flags:
            if not f.source_ids or not all(self.kb.source_ok(s) for s in f.source_ids):
                dropped.append(f)
            elif f.key not in seen:
                seen.add(f.key)
                ok.append(f)
        ok.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.rule_id))
        return ok, dropped
