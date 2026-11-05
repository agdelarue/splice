.PHONY: check lint test format deck-diagrams deck

check: lint test

lint:
	uv run --with ruff ruff check .
	uv run --with ruff ruff format --check .

format:
	uv run --with ruff ruff format .
	uv run --with ruff ruff check --fix .

test:
	uv run --with pytest --with pyyaml pytest

# Re-render deck diagrams (deck/diagrams/*.mmd -> .svg); needs Node.js for npx.
deck-diagrams:
	for f in deck/diagrams/*.mmd; do \
		npx -y @mermaid-js/mermaid-cli@11 -c deck/mermaid.json -b transparent -i "$$f" -o "$${f%.mmd}.svg" || exit 1; \
		printf '\n' >> "$${f%.mmd}.svg"; \
	done

# Export the Marp deck to /tmp/agentic-sdlc-deck.html.
deck:
	npx -y @marp-team/marp-cli@latest DECK.md --allow-local-files -o /tmp/agentic-sdlc-deck.html
