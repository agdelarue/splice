.PHONY: check lint test format

check: lint test

lint:
	uv run --with ruff ruff check .
	uv run --with ruff ruff format --check .

format:
	uv run --with ruff ruff format .
	uv run --with ruff ruff check --fix .

test:
	uv run --with pytest --with pyyaml pytest
