.PHONY: check lint workflows test specs format deck-diagrams deck

check: lint workflows test specs

lint:
	uv run --with ruff ruff check .
	uv run --with ruff ruff format --check .

# actionlint over this repository's workflows and the kit's reusable workflows (shell and Python linting off, for the
# same result everywhere).
workflows:
	uv run --with actionlint-py==1.7.12.25 actionlint -shellcheck= -pyflakes= .github/workflows/*.yml kit/.github/workflows/*.yml

format:
	uv run --with ruff ruff format .
	uv run --with ruff ruff check --fix .

test:
ifeq ($(wildcard tools/compatibility-source),)
	uv run --with pytest --with pyyaml pytest
else
	uv run --with pytest --with pyyaml python tools/compatibility_preview.py --check-pair
endif

# SPLICE's own spec check, run from this checkout's code (never handed over to a pinned release), so a change to the
# check itself proves itself.
specs:
	PYTHONPATH=kit/.github/skills/splice-cli/scripts python3 -c 'import sys; from delivery import specs; sys.exit(specs.main(sys.argv[1:]))'

# Re-render overview deck diagrams (docs/overview-specs/deck/diagrams/*.mmd -> .svg); needs Node.js for npx.
deck-diagrams:
	for f in docs/overview-specs/deck/diagrams/*.mmd; do \
		npx -y @mermaid-js/mermaid-cli@11 -c docs/overview-specs/deck/mermaid.json -b white -i "$$f" -o "$${f%.mmd}.svg" || exit 1; \
		printf '\n' >> "$${f%.mmd}.svg"; \
	done

# Export the Marp deck to /tmp/splice-deck.html.
deck:
	npx -y @marp-team/marp-cli@latest docs/overview-specs/deck.md --allow-local-files -o /tmp/splice-deck.html
