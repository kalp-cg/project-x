"""Retrieve passages with their sources. BM25 by default; pgvector when configured."""
from __future__ import annotations

import json
import math
import sqlite3
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .ingest import tokenize


@dataclass
class Passage:
    source: str
    text: str
    score: float


class Retriever(Protocol):
    def search(self, query: str, collections: list[str], k: int = 4) -> list[Passage]: ...


class BM25Retriever:
    """Okapi BM25 over the chunks of the requested collections.

    Lexical search suits project docs: they share vocabulary with the code
    (function names, error names), and it needs no embedding model or vector DB.
    """

    def __init__(self, db_path: Path, k1: float = 1.5, b: float = 0.75) -> None:
        self.db_path = Path(db_path)
        self.k1, self.b = k1, b

    def _load(self, collections: list[str]) -> list[tuple[str, str, list[str]]]:
        if not self.db_path.exists():
            return []
        marks = ",".join("?" * len(collections))
        with sqlite3.connect(self.db_path) as db:
            rows = db.execute(f"SELECT source, text, tokens FROM chunks WHERE collection IN ({marks})", collections)
            return [(s, t, json.loads(tok)) for s, t, tok in rows.fetchall()]

    def search(self, query: str, collections: list[str], k: int = 4) -> list[Passage]:
        docs = self._load(collections)
        terms = set(tokenize(query))
        if not docs or not terms:
            return []
        n = len(docs)
        avg_len = sum(len(d[2]) for d in docs) / n
        df = Counter(t for _, _, toks in docs for t in set(toks))
        scored = []
        for source, text, toks in docs:
            tf = Counter(toks)
            score = 0.0
            for t in terms & tf.keys():
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                f = tf[t]
                score += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(toks) / avg_len))
            if score > 0:
                scored.append(Passage(source, text, score))
        scored.sort(key=lambda p: -p.score)
        return scored[:k]


def get_retriever(backend: str, db_path: Path) -> Retriever:
    if backend == "pgvector":
        from .pgvector_store import PgVectorRetriever

        return PgVectorRetriever.from_env()
    return BM25Retriever(db_path)


def format_passages(passages: list[Passage]) -> str:
    if not passages:
        return "No matching passages in the project documents."
    return "\n\n".join(f"[{i}] source: {p.source}\n{p.text}" for i, p in enumerate(passages, 1))
