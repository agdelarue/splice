# Research

Research is dated input, never authority. Specs alone state desired behavior.

Each piece of research is one folder, `research/<date>-<slug>/`, holding whatever fits the question: a report, mock
variants, a prototype, measurements, a benchmark or a deck. An `afk-research` contract adds it through a PR. Research
never chooses between options. Report findings and limitations together. The human chooses; a requesting
exploration may use the result only when its contract names this folder.

Files under `research/` are never edited. An entire dated folder may be discarded, but deleting only part of an existing
folder is not allowed. A newer folder supersedes an older one; moving a file unchanged is allowed. Nothing other than
this `README.md` sits directly in `research/`.

Agents read a research folder only when their contract names it.

Keep independent research separate from disposable trials in `explorations/spikes/`. Product builds,
packages and tests must not consume either as product input.
