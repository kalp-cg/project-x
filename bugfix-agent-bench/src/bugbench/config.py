"""Settings, read once from the environment. Everything has a safe default."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Limits:
    """Hard limits per task. The agent is stopped when any one is hit."""

    max_steps: int = 40          # tool calls
    max_cost_usd: float = 1.00
    timeout_s: int = 600
    test_timeout_s: int = 60     # one pytest invocation


@dataclass(frozen=True)
class Settings:
    bench_dir: Path = field(default_factory=lambda: Path(_env("BUGBENCH_BENCH_DIR", str(PROJECT_ROOT / "benchmark"))))
    db_path: Path = field(default_factory=lambda: Path(_env("BUGBENCH_DB", str(PROJECT_ROOT / "runs" / "bugbench.db"))))
    sandbox: str = field(default_factory=lambda: _env("BUGBENCH_SANDBOX", "auto"))  # auto | docker | local
    docker_image: str = field(default_factory=lambda: _env("BUGBENCH_DOCKER_IMAGE", "bugbench-sandbox:py312"))
    default_model: str = field(default_factory=lambda: _env("BUGBENCH_MODEL", "claude-opus-5-5"))
    effort: str = field(default_factory=lambda: _env("BUGBENCH_EFFORT", "medium"))
    fallbacks: bool = field(default_factory=lambda: _env("BUGBENCH_FALLBACKS", "1") == "1")
    allow_writes: bool = field(default_factory=lambda: _env("BUGBENCH_ALLOW_WRITES", "0") == "1")


def settings() -> Settings:
    return Settings()
