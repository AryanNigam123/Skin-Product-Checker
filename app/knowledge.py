"""Loads and validates the curated data files (ingredients, rules, notes, sources)."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from .config import settings
from .text import fold


class KnowledgeBase:
    def __init__(self, data_dir: str | Path | None = None):
        d = Path(data_dir or settings.data_dir)
        read = lambda n: json.loads((d / n).read_text(encoding="utf-8"))
        self.ingredients: dict[str, dict] = {i["id"]: i for i in read("ingredients.json")}
        self.sources: dict[str, dict] = read("sources.json")
        rules = read("rules.json")
        self.rules: list[dict] = rules["rules"]
        self.category_groups: dict[str, list[str]] = {fold(k): v for k, v in rules.get("category_groups", {}).items()}
        self.notes: list[dict] = read("notes.json")

    def name(self, ingredient_id: str) -> str:
        return self.ingredients[ingredient_id]["inci"]

    def categories(self, ingredient_id: str) -> list[str]:
        return self.ingredients[ingredient_id]["categories"]

    def source_ok(self, source_id: str) -> bool:
        return source_id in self.sources

    def validate(self) -> list[str]:
        """Return a list of data problems (empty list = healthy)."""
        errs: list[str] = []
        alias_owner: dict[str, str] = {}
        all_cats = set()
        for i in self.ingredients.values():
            all_cats.update(i["categories"])
            if not self.source_ok(i["source"]):
                errs.append(f"ingredient {i['id']}: unknown source {i['source']}")
            for n in [i["inci"], i["id"].replace("_", " "), *i["aliases"]]:
                k = fold(n)
                if alias_owner.setdefault(k, i["id"]) != i["id"]:
                    errs.append(f"alias '{n}' maps to both {alias_owner[k]} and {i['id']}")
        for r in self.rules:
            if not self.source_ok(r["source"]):
                errs.append(f"rule {r['id']}: unknown source {r['source']}")
            for c in [r.get("a"), r.get("b"), r.get("category"), *r.get("categories", [])]:
                if c and c not in all_cats:
                    errs.append(f"rule {r['id']}: category '{c}' used by no ingredient")
        for n in self.notes:
            if not self.source_ok(n["source"]):
                errs.append(f"note {n['id']}: unknown source {n['source']}")
        return errs
