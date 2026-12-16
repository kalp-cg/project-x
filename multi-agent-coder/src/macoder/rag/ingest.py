"""Index project documents: split into heading-aware chunks, store them with their source.

Each chunk knows where it came from ("GUIDELINES.md § Rounding"), so every answer
built on it can cite it.
"""
from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

MAX_CHARS = 1200
_HEADING = re.compile(r"^(#{1,4})\s+(.*)$")
_TOKEN = re.compile(r"[a-z0-9]+")
STOPWORDS = frozenset(
    "a an and are as at be by for from has have if in into is it its of on or so that the their then "
    "there these this to was were when which with without".split()
)


@dataclass
class Chunk:
    collection: str
    source: str      # file § heading
    text: str


def tokenize(text: str) -> list[str]:
    """Lowercase words; snake_case and camelCase identifiers are also split into parts."""
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    words = _TOKEN.findall(text.lower().replace("_", " "))
    return [w for w in words if w not in STOPWORDS]


def chunk_markdown(collection: str, name: str, text: str) -> list[Chunk]:
    chunks: list[Chunk] = []
    path: list[str] = []
    buf: list[str] = []

    def flush() -> None:
        body = "\n".join(buf).strip()
        if not body:
            return
        source = f"{name} § {' › '.join(path)}" if path else name
        for part in _split(body):
            chunks.append(Chunk(collection, source, part))

    for line in text.splitlines():
        m = _HEADING.match(line)
        if m:
            flush()
            buf.clear()
            level = len(m.group(1))
            path[:] = path[: level - 1] + [m.group(2).strip()]
            continue
        buf.append(line)
    flush()
    return chunks


def _split(body: str) -> list[str]:
    if len(body) <= MAX_CHARS:
        return [body]
    parts, cur = [], ""
    for para in body.split("\n\n"):
        if cur and len(cur) + len(para) > MAX_CHARS:
            parts.append(cur.strip())
            cur = ""
        cur += para + "\n\n"
    if cur.strip():
        parts.append(cur.strip())
    return parts


def load_dir(collection: str, directory: Path) -> list[Chunk]:
    chunks = []
    for path in sorted(Path(directory).rglob("*")):
        if path.suffix.lower() in {".md", ".markdown", ".txt", ".rst"} and path.is_file():
            chunks.extend(chunk_markdown(collection, path.relative_to(directory).as_posix(), path.read_text()))
    return chunks


SCHEMA = """
CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    collection TEXT NOT NULL,
    source TEXT NOT NULL,
    text TEXT NOT NULL,
    tokens TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_collection ON chunks(collection);
"""


def ingest(db_path: Path, collection: str, directory: Path) -> int:
    """Replace a collection with the documents in ``directory``. Returns the number of chunks."""
    chunks = load_dir(collection, directory)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as db:
        db.executescript(SCHEMA)
        db.execute("DELETE FROM chunks WHERE collection = ?", (collection,))
        db.executemany(
            "INSERT INTO chunks (collection, source, text, tokens) VALUES (?, ?, ?, ?)",
            [(c.collection, c.source, c.text, json.dumps(tokenize(c.source + " " + c.text))) for c in chunks],
        )
    return len(chunks)


def ingest_eval_knowledge(db_path: Path, knowledge_dir: Path) -> dict[str, int]:
    """Each sub-folder of eval/knowledge becomes a collection."""
    return {d.name: ingest(db_path, d.name, d) for d in sorted(knowledge_dir.iterdir()) if d.is_dir()}
