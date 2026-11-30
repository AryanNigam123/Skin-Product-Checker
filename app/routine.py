"""Weekly routine planner: constraint satisfaction so no flagged pair shares a session (or a day)."""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations

from .models import Flag
from .rules import RuleEngine

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


@dataclass
class RoutineProduct:
    name: str
    ids: list[str]
    per_week: int = 3
    slot: str = "auto"          # auto | AM | PM


@dataclass
class RoutinePlan:
    ok: bool
    mode: str                   # "separate days" | "separate sessions" | "none"
    schedule: dict[str, dict[str, list[str]]]
    conflicts: list[tuple[str, str, list[Flag]]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _spread_key(days: tuple[int, ...]) -> int:
    """Prefer evenly spaced days (smaller gap difference is better)."""
    if len(days) in (0, 7):
        return 0
    gaps = [(days[(i + 1) % len(days)] - d) % 7 or 7 for i, d in enumerate(days)]
    return max(gaps) - min(gaps)


def _allowed_slots(p: RoutineProduct, cats: set[str]) -> list[str]:
    if p.slot in ("AM", "PM"):
        return [p.slot]
    if "retinoid" in cats:
        return ["PM"]
    if "uv_filter" in cats:
        return ["AM"]
    if cats & {"aha", "bha"}:
        return ["PM", "AM"]
    return ["AM", "PM"]


def plan_routine(products: list[RoutineProduct], engine: RuleEngine, separate_days: bool = True) -> RoutinePlan:
    kb = engine.kb
    n = len(products)
    cats = [{c for i in p.ids for c in kb.categories(i)} for p in products]
    conflicts: dict[tuple[int, int], list[Flag]] = {}
    for a in range(n):
        for b in range(a + 1, n):
            fl, _ = engine.cross_flags(products[a].ids, products[b].ids)
            fl = [f for f in fl if f.severity != "info"]    # only real cautions constrain the schedule
            if fl:
                conflicts[(a, b)] = fl
    notes = []
    for p in products:                                        # conflicts inside one product cannot be scheduled away
        fl, _ = engine.evaluate([type("I", (), {"id": i})() for i in p.ids])
        if any(f.kind == "no_layer" and f.severity != "info" for f in fl):
            notes.append(f"'{p.name}' already contains a flagged combination on its own; scheduling cannot separate it.")

    def conflict(a, b):
        return (min(a, b), max(a, b)) in conflicts

    degree = {i: sum(conflict(i, j) for j in range(n) if j != i) for i in range(n)}
    order = sorted(range(n), key=lambda i: (-degree[i], -products[i].per_week))
    cand = {k: sorted(combinations(range(7), k), key=_spread_key) for k in range(1, 8)}

    def solve(strict: bool) -> dict[int, tuple[str, frozenset]] | None:
        assign: dict[int, tuple[str, frozenset]] = {}
        budget = [200_000]

        def ok(i, slot, days):
            for j, (s2, d2) in assign.items():
                if conflict(i, j) and (days & d2 if strict else (slot == s2 and days & d2)):
                    return False
            return True

        def rec(k):
            if k == len(order):
                return True
            i = order[k]
            for slot in _allowed_slots(products[i], cats[i]):
                for days in cand[max(1, min(7, products[i].per_week))]:
                    budget[0] -= 1
                    if budget[0] < 0:
                        return False
                    d = frozenset(days)
                    if ok(i, slot, d):
                        assign[i] = (slot, d)
                        if rec(k + 1):
                            return True
                        del assign[i]
            return False

        return assign if rec(0) else None

    mode, assign = "separate days", None
    if separate_days:
        assign = solve(True)
    if assign is None:
        mode, assign = "separate sessions", solve(False)
    sched = {d: {"AM": [], "PM": []} for d in DAYS}
    cons = [(products[a].name, products[b].name, f) for (a, b), f in conflicts.items()]
    if assign is None:
        return RoutinePlan(False, "none", sched, cons, notes + ["No schedule keeps every flagged pair apart. Remove or swap a product."])
    for i, (slot, days) in assign.items():
        for d in days:
            sched[DAYS[d]][slot].append(products[i].name)
    if separate_days and mode != "separate days":
        notes.append("Could not keep flagged products on separate days; they are at least in separate AM/PM sessions.")
    return RoutinePlan(True, mode, sched, cons, notes)
