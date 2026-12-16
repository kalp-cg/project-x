# The sandbox every terminal command runs in. No network at run time (see runner.py).
# Build: docker build -t macoder-sandbox:py312 src/macoder/sandbox/
FROM python:3.12-slim
ENV PIP_NO_CACHE_DIR=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/* \
    && pip install "pytest==8.4.2" "ruff==0.14.0"
WORKDIR /work
