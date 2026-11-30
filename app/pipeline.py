"""High-level orchestration: parse -> normalize -> rules -> (RAG) -> explain."""
from __future__ import annotations

from dataclasses import dataclass

from .config import DISCLAIMER
from .explain import Explainer
from .knowledge import KnowledgeBase
from .models import Flag, Item, Profile, Report
from .normalizer import Normalizer
from .rag import RAG
from .routine import RoutinePlan, RoutineProduct, plan_routine
from .rules import RuleEngine
from .splitter import split_label
from .vision import LabelReader


@dataclass
class CompareReport:
    a: Report
    b: Report
    shared: list[str]
    only_a: list[str]
    only_b: list[str]
    cross_flags: list[Flag]
    disclaimer: str = DISCLAIMER


class Checker:
    def __init__(self, data_dir=None):
        self.kb = KnowledgeBase(data_dir)
        self.normalizer = Normalizer(self.kb)
        self.engine = RuleEngine(self.kb, self.normalizer)
        self.rag = RAG(self.kb)
        self.explainer = Explainer(self.rag)
        self.reader = LabelReader()

    def parse(self, text: str) -> list[Item]:
        main, optional = split_label(text)
        return [self.normalizer.to_item(r) for r in main] + [self.normalizer.to_item(r, True) for r in optional]

    def analyze(self, text: str, profile: Profile | None = None, explain: bool = True) -> Report:
        items = self.parse(text)
        flags, dropped = self.engine.evaluate(items, profile)
        used = self.explainer.explain(flags, use_llm=explain)
        return Report(items, flags, dropped, DISCLAIMER, used)

    def compare(self, text_a: str, text_b: str, profile: Profile | None = None, explain: bool = True) -> CompareReport:
        ra, rb = self.analyze(text_a, profile, explain), self.analyze(text_b, profile, explain)
        ids_a = list(dict.fromkeys(i.id for i in ra.items if i.id))
        ids_b = list(dict.fromkeys(i.id for i in rb.items if i.id))
        cross, _ = self.engine.cross_flags(ids_a, ids_b)
        self.explainer.explain(cross, use_llm=explain)
        name = self.kb.name
        return CompareReport(ra, rb,
                             [name(i) for i in ids_a if i in ids_b],
                             [name(i) for i in ids_a if i not in ids_b],
                             [name(i) for i in ids_b if i not in ids_a], cross)

    def product_ids(self, text: str) -> list[str]:
        return list(dict.fromkeys(i.id for i in self.parse(text) if i.id))

    def plan_routine(self, products: list[RoutineProduct], separate_days: bool = True) -> RoutinePlan:
        return plan_routine(products, self.engine, separate_days)
