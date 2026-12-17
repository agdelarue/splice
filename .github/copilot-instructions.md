## This repository is SPLICE itself

Here SPLICE core is the project: the product under development is `kit/` (what a release installs into a repository:
`kit/.github/` with the skills, all SPLICE code in `kit/.github/skills/splice-cli/scripts/`, the seeded files'
templates in `kit/.github/skills/splice-cli/templates/`, the reusable workflows' source in
`kit/.github/workflows/splice-*.yml`, the agent, the instructions file and the contract form) and the installer plugin
in `installer/`. "Improve the project instead" includes
them. Two SPLICEs coexist:

- The factory delivering work here is SPLICE installed in itself like in any repository: the root `.github/skills`,
  `.github/agents`, `.github/instructions` and `.splice/config.json` are the release it pins (`spliceVersion`,
  `spliceCommit`), and its thin workflows call that release's reusable workflows (installed as the root
  `.github/workflows/splice-*.yml` from the release whose kit ships them; before that, at its tag). Never edit the
  installed copy: change `kit/`. A PR's own changes never run the factory before they are released.
- A PR's changes are proven by the `check` suite (`make check`: lint, actionlint, tests and SPLICE's own spec check,
  run from the PR's `kit/` code, linting `kit/.github/workflows/` too) and, when engine paths change, the `canary`
  jobs, which run the scope, spec check and gate of the PR's own `kit/` `splice.py`. The specs under `docs/` are authoritative; every requirement carries a passing marked test.
- A PR that removes or renames a project-facing interface (a command or option, a configuration key, a reusable
  workflow or its inputs, outputs and secrets, a seeded template, a skill, the agent, the instructions, the contract
  form or a hook file) appends its old-to-new mapping and the adaptation projects need to
  `kit/.github/skills/splice-cli/interface-changes.json`, never editing earlier entries; the spec check reports an
  unrecorded removal, and promotion carries the mappings into the release notes.
- A release is a blessed preview: the version bump (`kit/.github/skills/splice-cli/version.json`,
  `installer/plugin.json` and `.github/plugin/marketplace.json`) lands in a PR, a full run on main tags a preview,
  and the human blesses it. Moving the factory to a new release is an ordinary upgrade contract (`splice.py upgrade`);
  rolling back is an upgrade to the older release.
