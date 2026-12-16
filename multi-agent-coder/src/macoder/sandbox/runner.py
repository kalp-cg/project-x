"""Where test commands run.

``DockerSandbox`` is the real one: no network, capped memory/CPU/pids, all
capabilities dropped, and only the task workspace mounted. ``LocalSandbox`` runs
the same command as a subprocess with a scrubbed environment; it exists for
development and CI machines without Docker and is *not* a security boundary.

Commands are argv lists, never shell strings, and only ``pytest`` is allowed.
"""
from __future__ import annotations

import os
import shlex
import shutil
import signal
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

MAX_OUTPUT = 8000
_PYTEST_FLAGS = ["-p", "no:cacheprovider", "--color=no"]


@dataclass
class ExecResult:
    exit_code: int
    output: str
    duration_s: float
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out


def clip(text: str, limit: int = MAX_OUTPUT) -> str:
    """Keep the head and the tail; pytest puts the useful part at the end."""
    if len(text) <= limit:
        return text
    head = limit // 4
    return f"{text[:head]}\n... [{len(text) - limit} chars cut] ...\n{text[-(limit - head):]}"


def parse_pytest_command(command: str | list[str]) -> list[str]:
    """Validate a pytest command and return its arguments (without 'pytest')."""
    argv = shlex.split(command) if isinstance(command, str) else list(command)
    if not argv or argv[0] != "pytest":
        raise ValueError("only pytest commands may run in the sandbox")
    for arg in argv[1:]:
        if arg.startswith("/") or ".." in arg.split("::")[0].split("/"):
            raise ValueError(f"argument escapes the workspace: {arg}")
    return argv[1:]


class Sandbox(Protocol):
    name: str

    def run(self, workspace: Path, argv: list[str], timeout_s: int) -> ExecResult: ...

    def run_pytest(self, workspace: Path, args: list[str], timeout_s: int) -> ExecResult: ...


class LocalSandbox:
    name = "local"

    def run_pytest(self, workspace: Path, args: list[str], timeout_s: int) -> ExecResult:
        return self.run(workspace, ["python", "-m", "pytest", *_PYTEST_FLAGS, *args], timeout_s)

    def run(self, workspace: Path, argv: list[str], timeout_s: int) -> ExecResult:
        """Run argv (no shell). ``python`` means this interpreter, which has pytest installed."""
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(workspace),
            "LANG": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONHASHSEED": "0",
        }
        if argv[0] == "python":
            argv = [sys.executable, *argv[1:]]
        start = time.monotonic()
        proc = subprocess.Popen(argv, cwd=workspace, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, start_new_session=True)
        try:
            out, _ = proc.communicate(timeout=timeout_s)
            return ExecResult(proc.returncode, clip(out), time.monotonic() - start)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            out, _ = proc.communicate()
            return ExecResult(124, clip(out + f"\n[timed out after {timeout_s}s]"), time.monotonic() - start, True)


class DockerSandbox:
    name = "docker"

    def __init__(self, image: str) -> None:
        self.image = image

    def run_pytest(self, workspace: Path, args: list[str], timeout_s: int) -> ExecResult:
        return self.run(workspace, ["python", "-m", "pytest", *_PYTEST_FLAGS, *args], timeout_s)

    def run(self, workspace: Path, argv: list[str], timeout_s: int) -> ExecResult:
        container = f"macoder-{uuid.uuid4().hex[:12]}"
        docker_argv = [
            "docker", "run", "--rm", "--name", container,
            "--network", "none", "--memory", "1g", "--cpus", "1", "--pids-limit", "256",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--user", f"{os.getuid()}:{os.getgid()}",
            "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp",
            "-v", f"{workspace.resolve()}:/work", "-w", "/work",
            self.image, *argv,
        ]
        start = time.monotonic()
        try:
            proc = subprocess.run(docker_argv, capture_output=True, text=True, timeout=timeout_s)
            return ExecResult(proc.returncode, clip(proc.stdout + proc.stderr), time.monotonic() - start)
        except subprocess.TimeoutExpired as exc:
            subprocess.run(["docker", "kill", container], capture_output=True, check=False)
            out = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            return ExecResult(124, clip(out + f"\n[timed out after {timeout_s}s]"), time.monotonic() - start, True)


def docker_available() -> bool:
    if not shutil.which("docker"):
        return False
    try:
        return subprocess.run(["docker", "info"], capture_output=True, timeout=10).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def get_sandbox(kind: str, image: str) -> Sandbox:
    if kind == "docker" or (kind == "auto" and docker_available()):
        return DockerSandbox(image)
    if kind in ("local", "auto"):
        if kind == "auto":
            print("[macoder] Docker is not running: using the LOCAL sandbox (no isolation).", file=sys.stderr)
        return LocalSandbox()
    raise ValueError(f"unknown sandbox: {kind}")
