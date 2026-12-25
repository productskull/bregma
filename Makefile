.PHONY: build check
build:
	cd ui && npm ci --ignore-scripts --no-audit --no-fund && npm run build

check: build
	uv sync --quiet
	uv run ruff check .
	uv run ruff format --check .
	uv run pytest
	cd ui && npm run typecheck && npm test
