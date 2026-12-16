.PHONY: install sandbox ingest validate test demo serve report

install:   ## Install dependencies
	uv sync

sandbox:   ## Build the Docker image the terminal MCP server runs commands in
	docker build -t macoder-sandbox:py312 src/macoder/sandbox/

ingest:    ## Index the internal docs (guidelines, engineering handbook, past PRs)
	uv run macoder ingest

validate:  ## Check every task fails before the fix and passes after
	uv run macoder validate

test:      ## Run the project's own tests (offline, no API key)
	MACODER_SANDBOX=local uv run pytest -q

demo:      ## Offline scripted run so the dashboard has something to show
	uv run macoder demo

serve:     ## Dashboard on http://127.0.0.1:8000
	uv run macoder serve

report:    ## Markdown results table for the README
	uv run macoder report --markdown
