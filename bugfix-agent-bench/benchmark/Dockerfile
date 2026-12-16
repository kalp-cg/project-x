# The sandbox every test command runs in. No network at run time (see sandbox.py).
# Build: docker build -t bugbench-sandbox:py312 benchmark/
FROM python:3.12-slim
ENV PIP_NO_CACHE_DIR=1 PYTHONDONTWRITEBYTECODE=1
RUN pip install "pytest==8.4.2"
WORKDIR /work
