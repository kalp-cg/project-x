.PHONY: install sandbox validate test demo serve report

install:   ## Install dependencies
	uv sync

sandbox:   ## Build the Docker image the tests run in
	docker build -t bugbench-sandbox:py312 benchmark/

validate:  ## Check every task fails before the fix and passes after
	uv run bugbench validate

test:      ## Run the project's own tests (offline, no API key)
	BUGBENCH_SANDBOX=local uv run pytest -q

demo:      ## Offline scripted run so the dashboard has something to show
	uv run bugbench demo

serve:     ## Dashboard on http://127.0.0.1:8000
	uv run bugbench serve

report:    ## Markdown results table for the README
	uv run bugbench report --markdown
