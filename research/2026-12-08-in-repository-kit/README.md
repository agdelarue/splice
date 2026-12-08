# SPLICE installed in the repository: decided changes and requirement map

This folder records the redesign of SPLICE's distribution, decided by the human on 2026-12-07 between 16:37 and 17:19
and relayed by the source project's Lead, and maps every SPLICE requirement ID it removed, re-meant or added. It
supersedes the rows of [Delivery spec migration map (final)](../2026-12-07-delivery-spec-migration-final/README.md)
listed under [Superseded rows](#superseded-rows); every other row of that map stands. The earlier folders are kept
unchanged, as research folders are never edited.

The SPLICE specs are authoritative ([Documentation](../../docs/README.md)); this folder is a dated record of what
changed and why, never authority.

## Decided changes

| # | Decision | Before |
|---|---|---|
| D1 | SPLICE is installed into each repository, per commit. Its SPLICE-owned files are byte for byte the pinned release's `kit/.github/` tree: `.github/skills/splice-*/` (all SPLICE code in `.github/skills/splice-cli/scripts/`, the release manifest `.github/skills/splice-cli/version.json`), `.github/agents/splice-factory-assistant.agent.md`, `.github/instructions/splice.instructions.md` and `.github/ISSUE_TEMPLATE/splice-contract.yml`. No launcher, no per-machine cache, no run-time fetch of SPLICE code | A user-level Copilot plugin held the skills, the agent and the engine; repositories held only configuration, a managed block, the contract form and thin workflows |
| D2 | The configuration is `.splice/config.json`, project-owned except its pin: `spliceVersion` and `spliceCommit` (the release's exact commit). `.splice/` holds configuration only | `.github/splice/config.json` with `spliceVersion` only |
| D3 | SPLICE's always-on rules live in `.github/instructions/splice.instructions.md` (`applyTo: "**"`); `.github/copilot-instructions.md` is never modified by SPLICE; every role reads the instructions file first | A managed block inside `.github/copilot-instructions.md` |
| D4 | The plugin is only an installer: `installer/plugin.json` and the `splice-init` skill. `/splice-init [version]` previews the release's own `install`, and on approval opens a setup PR on `splice/setup` with only the SPLICE-owned files and `.splice/config.json`. That is the only repository change outside a contract | The plugin was SPLICE; the Factory Assistant walked the whole setup in chat, one previewed step at a time |
| D5 | After the setup PR, the Factory Assistant runs doctor and files a "Finalize SPLICE setup" contract from a fixed template when doctor's `finalize-setup` line lists checks; `splice.py setup` seeds the project-owned files from the pinned release's templates; the ruleset step refuses until the default branch holds the gate workflow | Setup steps run by the Assistant directly |
| D6 (K1) | One SPLICE per repository: the pin on the default branch. An older checkout refuses (`version-skew`: pull and start a new chat); a newer one (only an upgrade Lead's worktree) runs the default branch's copy, extracted with `git archive`; `install` runs as the copy invoked; CI's workflow tag must equal the pin | A newer plugin handed commands to the pinned release fetched into a cache; an older plugin was told to update |
| D7 (K2) | Upgrades only when idle: an upgrade contract carries `splice-upgrade`; its dispatch refuses `upgrade-not-idle` while another issue is Running, Needs input or Merging, and other dispatches refuse `upgrade-active` while it is | No constraint |
| D8 (K3) | One queue step at a time per repository through a lease on GitHub (`refs/splice/queue-lease`), taken and released by compare and swap, expiring after 900 s; a step that cannot take it within 120 s is `state-unavailable`. Both numbers are design bounds, not measured durations | An exclusive host lock (`flock`) in the Git common directory, serializing one clone only |
| D9 (K4) | Only trusted accounts count: marked comments from accounts outside `delivery.trustedAuthors` are ignored (not malformed); record-writing commands refuse `untrusted-author` up front; the queue takes only the Lead's own branch PR in this repository, so an outside contributor's PR is adopted on the Lead's branch | Untrusted marked comments were listed as malformed; the queue step refused `wrong-context` only |
| D10 (K5) | Linux, macOS and WSL2 only; `splice.py` and `splice_init.py` refuse other platforms and WSL 1; doctor has a `platform` check | Unstated |
| D11 | An upgrade is a contract from a fixed template; `splice.py upgrade <version>` is the one command that runs another release: it fetches the target tag, verifies it and runs the target's `install`. Rollback is an upgrade to an older release | The Lead ran `install --apply` from an updated plugin; rollback reverted the pin; install never moved the pin back |
| D12 | CI identity: the scope job runs `splice.py ci kit-check` (input `check-kit`, default true; SPLICE's own canary passes false), failing when the SPLICE-owned files differ from the called release's kit or `spliceCommit` is not the workflow's commit; doctor's `splice-files` checks the same against the pinned release fetched at its tag and commit | Doctor compared only the contract form |
| D13 | Release rules, approved but not machine-checked: R2, minor and patch releases keep record and status formats and reusable workflow inputs and need no edit to project-owned files; R3, a major release reads open contracts' old records or `upgrade` lists the contracts to re-approve, and applies its project-file migrations through `upgrade`, previewed | None |
| D14 | Uninstalling removes the ruleset's required check first, then the workflows' SPLICE calls, then the SPLICE-owned files and `.splice/`; the per-clone hook resolves the primary checkout's `splice.py` at run time and goes quiet without it | Uninstall the plugin first; the hook embedded the plugin's path |
| D15 | SPLICE's repository: `kit/` is the product (`kit/.github/`, `kit/templates/`), `installer/` the plugin, and SPLICE is installed in itself like any repository at its pin; PIN-SELF-1 exempts its own source checked by its own code | Skills and engine at the repository root as the plugin |
| D16 | A repository on the 0.27-and-earlier layout is migrated by `install`, previewed: the configuration moves to `.splice/config.json` with pin and commit, `.github/splice/` goes, the managed block leaves `.github/copilot-instructions.md` (the file goes only when nothing else remains), `contract.yml` goes, the plugin recommendation leaves `.github/copilot/settings.json`, Renovate's custom manager reads the new path, and workflows running copied `.github/splice/scripts/` code are named | Earlier copies of code removed by install |

## Evidence

### Host loading (checked 2026-12-07)

- VS Code (its Copilot and Local harnesses), the Copilot CLI and the Copilot cloud agent load the repository's
  `.github/instructions/*.instructions.md`. `applyTo: "**"` is documented to apply when the agent works with a matching
  file, not guaranteed on the first turn before any file is touched; the Copilot CLI documentation says the
  instructions are "delivered when the agent reads or edits a matching file". Hence every SPLICE role reads
  `.github/instructions/splice.instructions.md` explicitly first (D3).
- Hosts discover project skills and agents only in the repository root's `.github/skills` and `.github/agents`; the
  Copilot CLI also walks up from the working directory to the Git root, never down. So SPLICE's own `kit/.github/`,
  the product under development, is not loaded as project skills from a session at SPLICE's repository root (D15).

Sources:
[VS Code custom instructions reference](https://code.visualstudio.com/docs/agents/reference/custom-instructions-reference),
[Copilot CLI: add custom instructions](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions),
[VS Code agent skills reference](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference).

### Queue lease probe (K3)

A live probe on GitHub showed that the REST ref update (`PATCH` on a ref with `force` false) accepted a
non-fast-forward update of a custom ref, so it is not a compare and swap. The GraphQL `updateRefs` mutation with
`beforeOid` is: creating a ref over an existing one fails, and a swap from a stale `beforeOid` fails. The lease
therefore moves only through `updateRefs`, and a readback decides the outcome.

## Requirement IDs

### Removed

| Old ID | Was | Now |
|---|---|---|
| INSTALL-TEAM-2 | Install lists the installing `gh` login in `delivery.trustedAuthors` | No requirement; the seeded configuration still lists the installer's login (installation spec introduction) |
| INSTALL-TEAM-5 | A newer plugin runs every command as the pinned release | Dropped with the plugin model; a newer checkout runs the default branch's copy (PIN-RUN-1) |

### Re-meant (same ID, new meaning)

| ID | Before | After |
|---|---|---|
| INSTALL-START-1 | `install` and `github-setup` preview first | `install`, `setup`, `upgrade` and `github-setup` preview first |
| INSTALL-FILES-1 | Install writes configuration and thin workflows, no code | SPLICE-owned files are the release's `kit/.github/` byte for byte; configuration project-owned except the pin |
| INSTALL-FILES-2 | Install keeps existing seeded files, moving pin and tags | `setup` keeps existing files, with notes |
| INSTALL-FILES-3 | Install moves pin and tags together | An upgrade moves SPLICE-owned files, pin, commit and tags together |
| INSTALL-FILES-4 | The pin never moves back | Stale SPLICE-owned files are removed (rollback is INSTALL-UPGRADE-3) |
| INSTALL-FILES-5 | `contract.yml` is SPLICE core | The contract form is the SPLICE-owned `splice-contract.yml` |
| INSTALL-FILES-6 | Only the managed block in `.github/copilot-instructions.md` changes | `.github/copilot-instructions.md` is never modified; rules in `.github/instructions/splice.instructions.md`; every role reads it first |
| INSTALL-FILES-7 | Earlier copies of SPLICE code are removed | An earlier layout is migrated, previewed |
| INSTALL-DOCTOR-2 | Not set up: names the setup steps | Not installed: names `/splice-init` |
| INSTALL-DOCTOR-3 | `version-pin`: plugin against pin | `version-pin`: pin and 40-hex commit; this SPLICE against the default branch's pin |
| INSTALL-DOCTOR-6 | `legacy-kit` | `legacy-layout` |
| INSTALL-DOCTOR-12 | `contract-form` | `splice-files`, byte identity with the pinned release |
| INSTALL-DOCTOR-13 | Includes the `instructions` check | `instructions` removed (covered by `splice-files`) |
| INSTALL-HOOK-1 | The hook runs the installed plugin's `splice.py` | The hook resolves the primary checkout's `splice.py` when it runs |
| INSTALL-ADOPT-9 | The Assistant walks the adoption with the human | The Finalize SPLICE setup Lead adopts; the ruleset follows the merged workflows |
| INSTALL-TEAM-1 | The plugin is recommended to collaborators | Teammates need only the repository; no plugin recommendation |
| INSTALL-TEAM-3 | An older plugin is refused | A checkout older than the default branch's pin is refused: pull and start a new chat |
| INSTALL-TEAM-4 | The Assistant names who updates the plugin | The Assistant tells the human to pull and start a new chat |
| INSTALL-UPGRADE-1 | Everyone updates the plugin after an upgrade merges | An upgrade is a contract from the fixed template, labelled `splice-upgrade`, under K2 |
| INSTALL-TOOL-1, INSTALL-TOOL-2, INSTALL-TOOL-3 | Fixes run by the Assistant; install seeds the test plan | Fixes are contract work; `setup` seeds the test job |
| INSTALL-REMOVE-1 | The hook goes quiet without the plugin | The hook goes quiet when the primary checkout has no SPLICE |
| PIN-RUN-1 | A newer plugin hands over to the pinned release | A newer checkout runs the default branch's copy, extracted with Git |
| PIN-RUN-2 | Reads the pin of the command's checkout | Reads the pins (own and default branch's) of the command's checkout |
| PIN-RUN-3 | Release cache (`SPLICE_CACHE`) | Extraction into `<git-common-dir>/splice/engines/<tree>/`, once per tree, checked against the pin |
| PIN-RUN-4 | The fetched tag's `plugin.json` must name the version | The tag must point to the expected commit and its `version.json` name the version |
| PIN-RUN-5 | An older plugin refuses: update the plugin | An older checkout refuses: pull and start a new chat |
| PIN-RUN-6 | Missing pin names the setup skill | Missing pin names `/splice-init` |
| PIN-INSTALL-1 | Install runs as the installed plugin | Install runs as a fetched release, from a kit, with `--commit` |
| PIN-INSTALL-2 | Pin and tags move together | Files, pin, commit and tags move together |
| PIN-INSTALL-3 | Install never moves the pin back | `upgrade` runs the target release's install, which may move the pin back |
| PIN-INSTALL-4 | `install` and `doctor` need the root | `install`, `setup`, `upgrade` and `doctor` need the root |
| PIN-DOCTOR-2 | Version pin: plugin against pin | Version pin: pin, commit, and this SPLICE against the default branch's pin |
| PIN-HOOK-1, PIN-HOOK-3 | The hook names the plugin's `splice.py` | The hook resolves the primary checkout's `splice.py` and is quiet without it |
| PIN-LAYOUT-1 | Install seeds files, Copilot settings included | `setup` seeds files; no Copilot settings |
| PIN-LAYOUT-2 | `contract.yml` and the `contract-form` check | `splice-contract.yml`, checked by `splice-files` and the CI kit check |
| PIN-LAYOUT-3 | Managed instructions block | SPLICE's instructions file; `.github/copilot-instructions.md` untouched |
| PIN-LAYOUT-4 | No SPLICE code in the repository | All SPLICE code in `.github/skills/splice-cli/scripts/`, none elsewhere |
| PIN-SELF-1 | Own source detected by `plugin.json` | Own source detected by `kit/.github/skills/splice-cli/version.json` |
| QUEUE-STEP-1 | Host lock on `splice-delivery-queue.lock` | The repository's queue lease on GitHub |
| REC-FORMAT-1 | An untrusted marked comment is listed as malformed | Applies to trusted authors' comments; untrusted ones are ignored (REC-TRUST-1) |
| CLI-ENTRY-2 | The pinned release cannot be fetched | The default branch's SPLICE cannot be extracted or started |
| CLI-CONTEXT-4 | Plugin older than the pin: update the plugin | Checkout older than the default branch's pin: pull and start a new chat |
| CLI-TOOL-2, CLI-TOOL-3 | Doctor lines; previews of `install`, `github-setup`, `clean` | Adds the `finalize-setup` line; previews also of `setup` and `upgrade` |
| CONFIG-FILE-1, CONFIG-FILE-3 | `.github/splice/config.json`; missing configuration names the setup skill | `.splice/config.json`; missing configuration names `/splice-init` |
| CONFIG-CI-3 | `install` and `doctor` reject a bad `ci.runsOn` | `install`, `setup` and `doctor` reject it |
| ASSIST-DOCTOR-2 | The Assistant walks fixes one previewed step at a time | Every fix is a contract; the Finalize SPLICE setup contract when `finalize-setup` lists checks |
| ASSIST-UPGRADE-1 | Ask the human to update the plugin, then file the upgrade | File the upgrade contract from its template, labelled `splice-upgrade`, dispatched under K2 |
| DEP-SPLICE-1 | The Lead runs `install --apply` | The Lead runs `splice.py upgrade <version> --apply`; template and label |
| DEP-DASH-5 | Dashboard lists SPLICE releases | Same, read from `.splice/config.json` by a Renovate custom manager |
| CI-SELF-2 | Canary on `.github/splice/` and `skills/splice-cli/` changes | Canary on `.splice/` and `kit/.github/skills/splice-cli/` changes |
| CI-SELF-4 | Rollback by reverting the pin change | Rollback by an upgrade to the earlier release |
| SPEC-ADOPT-5, SPEC-RES-4 | Install seeds the indexes and research README | `setup` seeds them |
| SPEC-CONFIG-1, SPEC-CONFIG-2 | `.github/splice/config.json` | `.splice/config.json` |
| WF-RUN-2 | Runs `splice/skills/splice-cli/scripts/splice.py` | Runs `splice/kit/.github/skills/splice-cli/scripts/splice.py` |
| Every "The plugin SHALL instruct" requirement (ASSIST-*, LEAD-*, DEP-*, LEARN-*, SPEC-*) | The plugin instructs the role | "The system SHALL instruct": the instructing skills and agent are now in the repository; the obligation is unchanged |

### Added

| ID | Requirement |
|---|---|
| INSTALL-INIT-1 to INSTALL-INIT-5 | `/splice-init` previews; the setup PR holds only the minimum; an installed repository is left alone; the tag must hold the release; the installer holds only `plugin.json` and `splice-init` |
| INSTALL-SETUP-1 to INSTALL-SETUP-3 | `setup` seeds project-owned files; the Finalize SPLICE setup contract; the ruleset waits for the gate workflow |
| INSTALL-DOCTOR-17, INSTALL-DOCTOR-18 | The `platform` check; the `finalize-setup` line |
| INSTALL-UPGRADE-2, INSTALL-UPGRADE-3 | `upgrade` is the only command running another release; rollback is an upgrade |
| INSTALL-UPGRADE-4, INSTALL-UPGRADE-5 | R2 and R3, in an `approved` feature |
| INSTALL-REMOVE-2 | The uninstall order, required check first |
| INSTALL-PLATFORM-1 | Linux, macOS and WSL2 only |
| PIN-RUN-7 | No bytecode beside the committed code |
| PIN-CI-2 | The scope job's kit check |
| PIN-DOCTOR-3 | `splice-files` byte identity |
| PIN-SELF-2 | SPLICE installs itself from its kit; hosts load only the root `.github/` |
| QUEUE-LEASE-1, QUEUE-LEASE-2 | Expired leases are taken over; take and release compare and swap |
| QUEUE-OWN-1 | Only the Lead's own branch PR in this repository is queued |
| LIFE-UPGRADE-1, LIFE-UPGRADE-2 | `upgrade-not-idle`, `upgrade-active` |
| REC-TRUST-1, REC-TRUST-2 | Untrusted marked comments are ignored; untrusted accounts write nothing (`untrusted-author`) |

## Superseded rows

These rows of [Delivery spec migration map (final)](../2026-12-07-delivery-spec-migration-final/README.md) now read:

| Source ID or section | Source document | SPLICE ID(s) or disposition |
|---|---|---|
| 3. Exact Formats: record marker, common fields, per-kind extension table | delivery-lifecycle.md | REC-FORMAT-1, REC-FORMAT-2, REC-FORMAT-3, REC-FORMAT-4, REC-FORMAT-5, REC-FORMAT-6, REC-FORMAT-7, REC-REV-1, REC-TRUST-1, REC-TRUST-2 |
| 4. Isolation And Layout: role agents, skills and scripts tree | delivery-lifecycle.md | One SPLICE per repository (layout introduction), PIN-LAYOUT-1, PIN-LAYOUT-4, INSTALL-FILES-1, PIN-SELF-2; decided change: the in-repository agent and skill tree is kept, as SPLICE-owned files installed from the release's `kit/.github/` (D1), no longer dropped for a plugin |
| 5. Host lock | delivery-lifecycle.md | QUEUE-STEP-1, QUEUE-LEASE-1, QUEUE-LEASE-2; decided change: a lease on GitHub replaces the host lock (D8) |
| 5. Q1 One at a time | delivery-lifecycle.md | QUEUE-SLOT-1, QUEUE-STEP-1, QUEUE-LEASE-2, CI-LANE-1 |
| 5. Q6 Robust to events | delivery-lifecycle.md | CLI-RETRY-1, CLI-RETRY-2, REC-OPERATION-1, QUEUE-STEP-1, QUEUE-LEASE-1 (a dead holder's lease expires) |
| DE-CIQ-5 | ci-queue.md | QUEUE-STEP-1, QUEUE-LEASE-1, CLI-RETRY-2, REC-OPERATION-1 |
