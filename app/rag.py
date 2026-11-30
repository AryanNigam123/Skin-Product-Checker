"""Retrieval over ingredient and interaction notes.

Lookup order: exact by ingredient ID / rule ID first, embeddings only for free-text questions.
Default embedder is a dependency-free hashing TF-IDF; set EMBEDDER=sbert to use sentence-transformers.
"""
from __future__ import annotations

import math
import re
import zlib
from dataclasses import dataclass, field

import numpy as np

from .config import settings
from .knowledge import KnowledgeBase
from .models import Flag
from .text import fold


@dataclass
class Chunk:
    id: str
    title: str
    text: str
    source: str
    kind: str                                   # ingredient | interaction
    ingredient_ids: list[str] = field(default_factory=list)
    rules: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)


class HashingEmbedder:
    """Signed feature hashing of unigrams+bigrams with IDF weighting. Deterministic, no downloads."""

    def __init__(self, dim: int = 1024):
        self.dim = dim
        self.idf = np.ones(dim, dtype=np.float32)

    def _feats(self, text: str) -> list[str]:
        toks = fold(text).split()
        return toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]

    def _vec(self, text: str) -> np.ndarray:
        v = np.zeros(self.dim, dtype=np.float32)
        for f in self._feats(text):
            h = zlib.crc32(f.encode())
            v[h % self.dim] += 1.0 if (h >> 16) & 1 else -1.0
        return v

    def fit(self, docs: list[str]) -> None:
        df = np.zeros(self.dim, dtype=np.float32)
        for d in docs:
            df += (np.abs(self._vec(d)) > 0)
        self.idf = (np.log((1 + len(docs)) / (1 + df)) + 1).astype(np.float32)

    def embed(self, docs: list[str]) -> np.ndarray:
        m = np.stack([np.sign(v) * np.log1p(np.abs(v)) * self.idf for v in map(self._vec, docs)])
        return m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)


class SbertEmbedder:
    def __init__(self, model: str = "sentence-transformers/all-MiniLM-L6-v2"):
        from sentence_transformers import SentenceTransformer  # optional dependency
        self.m = SentenceTransformer(model)

    def fit(self, docs):  # no-op
        pass

    def embed(self, docs):
        return np.asarray(self.m.encode(docs, normalize_embeddings=True), dtype=np.float32)


def make_embedder():
    if settings.embedder == "sbert":
        try:
            return SbertEmbedder()
        except Exception:  # fall back rather than crash
            pass
    return HashingEmbedder()


def build_chunks(kb: KnowledgeBase) -> list[Chunk]:
    chunks = []
    for i in kb.ingredients.values():
        text = f"{i['inci']} ({i['function']}). {i['note']}"
        chunks.append(Chunk(f"ING_{i['id']}", i["inci"], text, i["source"], "ingredient", [i["id"]], [], i["categories"]))
    for n in kb.notes:
        chunks.append(Chunk(n["id"], n["title"], f"{n['title']}. {n['text']}", n["source"], "interaction",
                            n.get("ingredients", []), n.get("rules", []), n.get("categories", [])))
    return chunks


class RAG:
    def __init__(self, kb: KnowledgeBase, embedder=None):
        self.kb = kb
        self.chunks = build_chunks(kb)
        self.embedder = embedder or make_embedder()
        texts = [c.text for c in self.chunks]
        self.embedder.fit(texts)
        self.matrix = self.embedder.embed(texts)

    def by_ingredient(self, ids: list[str]) -> list[Chunk]:
        want = {f"ING_{i}" for i in ids}
        return [c for c in self.chunks if c.id in want]

    def for_flag(self, flag: Flag) -> list[Chunk]:
        """Exact retrieval: the notes tied to this rule plus the notes for the flagged ingredients."""
        out = [c for c in self.chunks if flag.rule_id in c.rules]
        out += self.by_ingredient(flag.item_ids)
        return list({c.id: c for c in out}.values())

    def search(self, query: str, k: int | None = None) -> list[tuple[Chunk, float]]:
        k = k or settings.top_k
        q = self.embedder.embed([query])[0]
        scores = self.matrix @ q
        # Boost exact signals: ingredient names mentioned in the question, and interaction
        # notes whose categories are covered by those mentioned ingredients.
        qf = " " + fold(query) + " "
        mentioned = [c for c in self.chunks if c.kind == "ingredient" and f" {fold(self.kb.name(c.ingredient_ids[0]))} " in qf]
        mentioned_cats = {cat for c in mentioned for cat in c.categories}
        for idx, c in enumerate(self.chunks):
            if c.kind == "ingredient" and c in mentioned:
                scores[idx] += 0.3
            elif c.kind == "interaction" and c.categories:
                covered = len(set(c.categories) & mentioned_cats)
                if covered >= min(2, len(c.categories)):
                    scores[idx] += 0.6 + 0.1 * covered
        top = np.argsort(-scores)[:k]
        return [(self.chunks[i], float(scores[i])) for i in top if scores[i] > 0.05]
