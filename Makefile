.PHONY: check lint workflows test specs format deck-diagrams deck

check: lint workflows test specs

lint:
	uv run --with ruff ruff check .
	uv run --with ruff ruff format --check .

# actionlint over SPLICE's own workflows (shell and Python linting off, for the same result everywhere). It does not
# know the job.workflow_repository and job.workflow_sha contexts reusable workflows use, so those are ignored.
workflows:
	uv run --with actionlint-py==1.7.12.25 actionlint -shellcheck= -pyflakes= \
		-ignore 'property "workflow_(repository|sha)" is not defined' .github/workflows/*.yml

format:
	uv run --with ruff ruff format .
	uv run --with ruff ruff check --fix .

test:
	uv run --with pytest --with pyyaml pytest

# SPLICE's own spec check, run from this checkout's code (never handed over to a pinned release), so a change to the
# check itself proves itself.
specs:
	PYTHONPATH=kit/.github/skills/splice-cli/scripts python3 -c 'import sys; from delivery import specs; sys.exit(specs.main(sys.argv[1:]))'

# Re-render deck diagrams (deck/diagrams/*.mmd -> .svg); needs Node.js for npx.
deck-diagrams:
	for f in deck/diagrams/*.mmd; do \
		npx -y @mermaid-js/mermaid-cli@11 -c deck/mermaid.json -b white -i "$$f" -o "$${f%.mmd}.svg" || exit 1; \
		printf '\n' >> "$${f%.mmd}.svg"; \
	done

# Export the Marp deck to /tmp/splice-deck.html.
deck:
	npx -y @marp-team/marp-cli@latest DECK.md --allow-local-files -o /tmp/splice-deck.html
