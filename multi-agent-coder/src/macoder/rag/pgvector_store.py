"""Optional pgvector backend: Voyage embeddings in PostgreSQL.

Install with `uv sync --extra pgvector`, then set DATABASE_URL and VOYAGE_API_KEY and
MACODER_RAG_BACKEND=pgvector. The default BM25 backend needs none of this.
"""
from __future__ import annotations

import os

from .ingest import Chunk
from .retrieve import Passage

MODEL = os.environ.get("MACODER_EMBED_MODEL", "voyage-code-3")
DIM = int(os.environ.get("MACODER_EMBED_DIM", "1024"))


class PgVectorRetriever:
    def __init__(self, dsn: str) -> None:
        import psycopg
        import voyageai
        from pgvector.psycopg import register_vector

        self._conn = psycopg.connect(dsn, autocommit=True)
        self._conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        register_vector(self._conn)
        self._conn.execute(
            f"CREATE TABLE IF NOT EXISTS chunks (id bigserial PRIMARY KEY, collection text NOT NULL, "
            f"source text NOT NULL, text text NOT NULL, embedding vector({DIM}) NOT NULL)"
        )
        self._voyage = voyageai.Client()

    @classmethod
    def from_env(cls) -> PgVectorRetriever:
        return cls(os.environ["DATABASE_URL"])

    def _embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        return self._voyage.embed(texts, model=MODEL, input_type=input_type, output_dimension=DIM).embeddings

    def ingest(self, collection: str, chunks: list[Chunk]) -> int:
        import numpy as np

        self._conn.execute("DELETE FROM chunks WHERE collection = %s", (collection,))
        vectors = self._embed([f"{c.source}\n{c.text}" for c in chunks], "document") if chunks else []
        with self._conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO chunks (collection, source, text, embedding) VALUES (%s, %s, %s, %s)",
                [(c.collection, c.source, c.text, np.array(v)) for c, v in zip(chunks, vectors)],
            )
        return len(chunks)

    def search(self, query: str, collections: list[str], k: int = 4) -> list[Passage]:
        import numpy as np

        (vec,) = self._embed([query], "query")
        rows = self._conn.execute(
            "SELECT source, text, 1 - (embedding <=> %s) AS score FROM chunks WHERE collection = ANY(%s) "
            "ORDER BY embedding <=> %s LIMIT %s",
            (np.array(vec), collections, np.array(vec), k),
        ).fetchall()
        return [Passage(s, t, float(score)) for s, t, score in rows]
