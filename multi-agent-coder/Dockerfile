# The dashboard + API, for Render/Railway/Fly. It only reads the results database.
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
COPY eval/tasks.jsonl ./eval/tasks.jsonl
COPY runs ./runs
RUN uv sync --frozen --no-dev
ENV MACODER_DB=/app/runs/macoder.db MACODER_EVAL_DIR=/app/eval PORT=8000
CMD ["sh", "-c", "uv run --no-sync uvicorn macoder.api.main:app --host 0.0.0.0 --port ${PORT}"]
