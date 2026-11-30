from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional

SEVERITY_ORDER = {"high": 0, "caution": 1, "info": 2}


@dataclass
class Profile:
    skin_type: str = "normal"                       # normal | dry | oily | combination | sensitive
    conditions: list[str] = field(default_factory=list)  # eczema | rosacea | acne | pregnant
    allergies: list[str] = field(default_factory=list)   # free text, e.g. "linalool", "fragrance"

    def tags(self) -> set[str]:
        tags = {f"skin:{self.skin_type.lower()}"}
        tags |= {f"condition:{c.lower()}" for c in self.conditions}
        return tags

    @classmethod
    def from_dict(cls, d: dict | None) -> "Profile":
        d = d or {}
        return cls(d.get("skin_type", "normal"), list(d.get("conditions", [])), list(d.get("allergies", [])))


@dataclass
class Item:
    raw: str
    id: Optional[str] = None
    inci: Optional[str] = None
    method: str = "unmatched"       # exact | fuzzy | ambiguous | unmatched
    score: float = 0.0
    optional: bool = False          # came from a "may contain" / "+/-" list

    @property
    def display(self) -> str:
        return self.inci or self.raw


@dataclass
class Flag:
    rule_id: str
    kind: str
    severity: str                   # high | caution | info
    title: str
    item_ids: list[str]
    items: list[str]
    message: str                    # written by the rule (deterministic)
    source_ids: list[str]
    scope: str = "product"          # product | cross
    explanation: str = ""           # plain-language text from the LLM or template

    @property
    def key(self) -> str:
        return f"{self.rule_id}|{self.title}|{'+'.join(sorted(self.item_ids or self.items))}"


@dataclass
class Report:
    items: list[Item]
    flags: list[Flag]
    dropped_flags: list[Flag]       # flags removed because a source did not resolve
    disclaimer: str
    llm_used: bool = False

    @property
    def unmatched(self) -> list[Item]:
        return [i for i in self.items if i.id is None]

    def to_dict(self) -> dict:
        return asdict(self)
