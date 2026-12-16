"""Settings, read from the environment. Every value has a safe default."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Limits:
    """Hard limits per task; the run stops when any is hit."""

    max_steps: int = 50          # tool calls across all agents
    max_cost_usd: float = 1.50
    timeout_s: int = 900
    test_timeout_s: int = 60
    max_test_retries: int = 2    # tests fail -> back to coder
    max_review_rounds: int = 1   # reviewer says revise -> back to coder


@dataclass(frozen=True)
class Settings:
    eval_dir: Path = field(default_factory=lambda: Path(_env("MACODER_EVAL_DIR", str(PROJECT_ROOT / "eval"))))
    db_path: Path = field(default_factory=lambda: Path(_env("MACODER_DB", str(PROJECT_ROOT / "runs" / "macoder.db"))))
    rag_db: Path = field(default_factory=lambda: Path(_env("MACODER_RAG_DB", str(PROJECT_ROOT / "runs" / "knowledge.db"))))
    rag_backend: str = field(default_factory=lambda: _env("MACODER_RAG_BACKEND", "bm25"))  # bm25 | pgvector
    sandbox: str = field(default_factory=lambda: _env("MACODER_SANDBOX", "auto"))
    docker_image: str = field(default_factory=lambda: _env("MACODER_DOCKER_IMAGE", "macoder-sandbox:py312"))
    model: str = field(default_factory=lambda: _env("MACODER_MODEL", "claude-opus-5-5"))
    effort: str = field(default_factory=lambda: _env("MACODER_EFFORT", "medium"))
    fallbacks: bool = field(default_factory=lambda: _env("MACODER_FALLBACKS", "1") == "1")
    mcp_transport: str = field(default_factory=lambda: _env("MACODER_MCP_TRANSPORT", "memory"))  # memory | stdio
    app_db: str | None = field(default_factory=lambda: os.environ.get("MACODER_APP_DB"))  # read-only test data
    github_token: str | None = field(default_factory=lambda: os.environ.get("GITHUB_TOKEN"))
    allow_writes: bool = field(default_factory=lambda: _env("MACODER_ALLOW_WRITES", "0") == "1")


def settings() -> Settings:
    return Settings()
