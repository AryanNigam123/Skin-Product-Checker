"""Plain-language explanations. The LLM may only reword flags that code already produced."""
from __future__ import annotations

import json
import re

from . import llm
from .models import Flag, Profile
from .rag import RAG

EXPLAIN_SYSTEM = """You explain pre-computed skincare ingredient flags in plain, calm language.
Rules:
- Use ONLY the facts in the provided flag message and notes. Do not add new facts, new flags, or new ingredients.
- Never diagnose, never say a product is "safe" or "unsafe", and never give medical advice. Say "may", "commonly advised".
- 1-2 short sentences per flag. Mention the ingredient names.
- Return ONLY JSON: {"explanations": {"<flag id>": "<text>"}} using exactly the flag ids provided."""

ASK_SYSTEM = """You answer skincare ingredient questions using ONLY the numbered passages provided.
- Cite passages inline like [N_RET_ACID] using the passage ids.
- If the passages do not answer the question, say you do not have a sourced answer.
- Do not give medical advice or diagnose; say "may" and "commonly advised". Keep it under 120 words."""


class Explainer:
    def __init__(self, rag: RAG):
        self.rag = rag

    @property
    def available(self) -> bool:
        return llm.available()

    def explain(self, flags: list[Flag], use_llm: bool = True) -> bool:
        """Fill flag.explanation in place. Returns True if the LLM was used."""
        for f in flags:
            f.explanation = f.message                       # deterministic fallback, always present
        if not flags or not use_llm or not self.available:
            return False
        payload = {}
        for n, f in enumerate(flags, 1):
            payload[f"f{n}"] = {"severity": f.severity, "ingredients": f.items, "message": f.message,
                                "notes": [c.text for c in self.rag.for_flag(f)][:4]}
        try:
            raw = llm.complete(EXPLAIN_SYSTEM, json.dumps(payload), max_tokens=1500)
            data = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))["explanations"]
        except Exception:
            return False
        for n, f in enumerate(flags, 1):
            text = data.get(f"f{n}")
            if isinstance(text, str) and text.strip():
                f.explanation = text.strip()[:600]
        return True

    def ask(self, question: str, profile: Profile | None = None, use_llm: bool = True):
        """Return (answer_or_None, [(chunk, score)]). Without an LLM the caller shows the passages."""
        hits = self.rag.search(question)
        if not hits or not use_llm or not self.available:
            return None, hits
        passages = "\n\n".join(f"[{c.id}] {c.text} (source: {c.source})" for c, _ in hits)
        try:
            return llm.complete(ASK_SYSTEM, f"Question: {question}\n\nPassages:\n{passages}", 500).strip(), hits
        except Exception:
            return None, hits
