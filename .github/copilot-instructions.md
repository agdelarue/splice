## This repository is SPLICE itself

Here SPLICE core is the project: the product under development is `kit/` (what a release installs into a repository:
`kit/.github/` with the skills, all SPLICE code in `kit/.github/skills/splice-cli/scripts/`, the agent, the
instructions file and the contract form; `kit/templates/` with the seeded files), the reusable workflows in
`.github/workflows/splice-*.yml` and the installer plugin in `installer/`. "Improve the project instead" includes
them. Two SPLICEs coexist:

- The factory delivering work here is SPLICE installed in itself like in any repository: the root `.github/skills`,
  `.github/agents`, `.github/instructions` and `.splice/config.json` are the release it pins (`spliceVersion`,
  `spliceCommit`), and its thin workflows call SPLICE's reusable workflows at that tag. Never edit the installed
  copy: change `kit/`. A PR's own changes never run the factory before they are released.
- A PR's changes are proven by the `check` suite (`make check`: lint, actionlint, tests and SPLICE's own spec check,
  run from the PR's `kit/` code) and, when engine paths change, the `canary` jobs, which call the PR's own reusable
  workflows. The specs under `docs/` are authoritative; every requirement carries a passing marked test.
- A release is a blessed preview: the version bump (`kit/.github/skills/splice-cli/version.json`,
  `installer/plugin.json` and `.github/plugin/marketplace.json`) lands in a PR, a full run on main tags a preview,
  and the human blesses it. Moving the factory to a new release is an ordinary upgrade contract (`splice.py upgrade`);
  rolling back is an upgrade to the older release.
