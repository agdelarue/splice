---
type: design-spec
summary: "How to install SPLICE into a repository, add teammates, upgrade, roll back and uninstall it."
covers: ["docs/product-specs/factory/installation.md", "docs/technical-specs/factory/pinned-execution.md", "docs/technical-specs/factory/configuration.md", "docs/product-specs/factory/exploration.md", "docs/technical-specs/factory/exploration.md"]
---

# Installation

SPLICE is installed **into your repository** and versioned with it. You install one small thing once, the SPLICE
installer plugin, and run `/splice-init` in a repository: in that one chat it installs SPLICE through a setup pull
request it merges, turns on the gate and checks the factory is ready. Then you talk to the **SPLICE Factory
Assistant**, and everything else (every upgrade, every change) is a contract a Delivery Lead delivers. The rules behind every step are in
[Installation and doctor](../product-specs/factory/installation.md); this page shows how to go through them.

## What lands in your repository

The inventory below describes the installed 0.39.0 release. With [Exploration](../product-specs/factory/exploration.md) in 0.40.0,
the kit also installs the shared skill and workspace canvas extension. Only the canvas code
sits outside the CLI skill. Using it is optional; verifying both components is not.
Upgrades and rollbacks must check compatibility through integration, even for newly filed work.
Removing those components leaves your boards, experiments and unrelated extensions alone.

SPLICE comes with every checkout: the agent, the skills, `splice.py` and SPLICE's reusable workflows are files of
your repository, pinned to one release. There is no plugin to keep in sync, no per-machine cache and no download at
run time: only `/splice-init` and the Lead delivering an upgrade reach SPLICE's repository, so your repository keeps working, locally and
in CI, even if SPLICE's repository is private or unreachable.

| In your repository | What it is | Who changes it |
|---|---|---|
| `.github/skills/splice-*/` | SPLICE's skills; `.github/skills/splice-cli/scripts/` holds all SPLICE code (`splice.py` and `delivery/`), `.github/skills/splice-cli/version.json` its release, `.github/skills/splice-cli/templates/` the files setup seeds | Only an upgrade |
| `.github/workflows/splice-*.yml` | SPLICE's reusable workflows, which your thin workflows call | Only an upgrade |
| `.github/agents/splice-factory-assistant.agent.md` | The SPLICE Factory Assistant agent | Only an upgrade |
| `.github/instructions/splice.instructions.md` | SPLICE's always-on rules (`applyTo: "**"`) | Only an upgrade |
| `.github/ISSUE_TEMPLATE/splice-contract.yml` | The contract form | Only an upgrade |
| `.splice/config.json` | Your settings, and the pin: `spliceVersion` and `spliceCommit` (the release's exact commit) | You; the pin only through an upgrade |
| Thin workflows, `renovate.json`, PR template, spec and research indexes | Seeded by `/splice-init` (step 2.2); SPLICE jobs call the installed reusable workflows locally (`uses: ./.github/workflows/splice-<name>.yml`) | You |

The first five rows are **SPLICE-owned**: byte for byte the pinned release's files. `doctor`, the CI of every pull
request that keeps the pin and the queue's merge checks refuse any difference, so a hand edit fails; a pull request
moving the pin is judged by its target release's own checks, so a pin moved without its files fails. Everything else is your **project
layer**, where the factory's learnings land. SPLICE never touches `.github/copilot-instructions.md`: it is yours.
`.splice/` holds configuration only, never code.

**You never run `splice.py`.** The installer, the Factory Assistant, the Leads, the per-clone Git hook and the reusable workflows
run it; you talk to the Assistant. SPLICE adds no Makefile targets or wrappers: the project commands in
`config.json` are any shell command your project chooses
([Installation and doctor](../product-specs/factory/installation.md#no-human-entry-point-and-no-build-tool)).

## Before you start

- Linux, macOS or WSL2 (on Windows, use WSL2; WSL 1 is refused).
- GitHub Copilot in VS Code or the Copilot CLI.
- `git` and Python 3.11+.
- The GitHub CLI, logged in with the `repo` and `project` scopes: `gh auth login`, then
  `gh auth refresh -s project`.
- A GitHub repository with an `origin` remote, and a clean working tree.

## 1. Install the installer plugin (once per machine)

| Where | How |
|---|---|
| Copilot CLI | From any directory, run `copilot plugin marketplace add agdelarue/splice`, then `copilot plugin install splice@splice`. |
| VS Code | Use [this marketplace install link](https://vscode.dev/redirect?url=vscode%3A%2F%2Fchat-plugin%2Finstall%3Fsource%3Dagdelarue%252Fsplice%26plugin%3Dsplice) and confirm the marketplace and plugin. |

Install the plugin once per machine. The CLI commands install it into your user profile, not a repository. Then run
`/splice-init` in each repository. The plugin holds only `plugin.json` and the `splice-init` skill. Its own version
never matters to a repository after `/splice-init`.

For a **fresh** setup, step 1.1 compares the running installer with the published stable plugin, not
the requested repository release or an unpublished source branch. Where permitted, Copilot CLI can
[update just `splice`](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-plugin-reference).
In [VS Code](https://code.visualstudio.com/docs/agent-customization/agent-plugins) manage the plugin there.
An update on disk is not enough: restart or open a fresh session if needed and repeat the original request.
Installers predating this check need a manual update. Completed installations just show their pin and
supported next steps; `/splice-init` never upgrades them.

## 2. Run `/splice-init` in your repository

In the repository's main folder, run `/splice-init` (or `/splice-init 0.28.0` for a given release; the default is
the latest release). The chat starts with the whole route, then shows each numbered step as it runs, with a bold
`STEP x.y / 4.4` banner and its results: `✓` done, `↷` skipped, `…` waiting, `✗` failed (with its fix) and `?` a
question with its recommended answer.

```text
=== SPLICE INSTALL · 4 phases · steps 1.1 → 4.4 ===
1 Check    1.1 Earlier install · 1.2 Tools · 1.3 Repository · 1.4 Release
2 Install  2.1 SPLICE files · 2.2 Project files · 2.3 Labels · 2.4 Project
           2.5 Security · 2.6 Your approval · 2.7 Setup PR
3 Merge    3.1 Checks · 3.2 Review · 3.3 Merge · 3.4 Pull
4 Gate     4.1 Ruleset · 4.2 Doctor · 4.3 Project setting · 4.4 Open the Assistant
```

| Phase | What happens |
|---|---|
| 1 Check | A completed installation stops here and changes nothing (use the Factory Assistant); an unfinished run resumes. Then your tools (platform, Python 3.11+, git, gh with `repo` and `project`), the repository (default branch read from the remote, clean checkout, admin rights) and the release: its tag must point to the commit fetched and its `version.json` must hold that version. Releases before 0.28.0 are refused. |
| 2 Install | On the branch `splice/setup`: SPLICE's files and `.splice/config.json`, then the project files from the installed templates (existing files are kept), your existing CI wired under SPLICE's scope and gate, the labels, a new delivery Project titled `SPLICE - <repository name>` with its six lanes, usage fields and Board (existing Projects are left untouched), and Dependabot alerts on with automatic fix PRs off. Step 2.6 shows you the summary; your approval authorizes opening and merging the setup PR and requiring the gate. |
| 3 Merge | Each check of the setup PR as it passes, SPLICE's gate included; any required review, naming whom it waits on; the installer's merge; and a pull of the default branch. |
| 4 Gate | The default-branch ruleset requiring `gate / CI gate` (an existing ruleset is updated, never duplicated; rules SPLICE cannot change are reported with their fix), every doctor check until all pass, including this clone's cleanup hook, and guidance to turn off **Auto-add sub-issues to project** in the Project's **Workflows** settings. It ends with `DONE 4.4 / 4.4`: open a new chat with the SPLICE Factory Assistant. |

At 2.1, before writing files, a supporting release guides you through shared Routine, Standard and Critical
Lead models and preferred AI credit ranges. Confirm the exact choices for this setup PR, explicitly proceed
without profiles, or cancel. An older release may support only models with its own ranges. Personal preferences
and the Assistant model are not changed. This choice does not approve the PR: review the full summary at 2.6.
Resuming keeps the verified release, commit and confirmed choices even if a newer release appears. A changed
preview needs fresh approval; a conflicting target or moved tag stops setup.

Integration questions come only where no safe default exists: the command of existing tests that cannot be inferred, and which
of several conflicting earlier SPLICE record keys to keep. Everything else keeps what already works and removes
nothing, and each overlap is shown with that default. If a step fails, it stops there with its fix; rerun
`/splice-init` to resume at that step, without rolling back what was done or creating anything twice. There is no
follow-on setup contract.

`--project-number N` is only for a reinstall onto a Project that already has exactly SPLICE's six lanes, required
fields and a Board grouped by Status; it reuses that Project unchanged. Any other numbered Project is refused before
anything is written, with guidance to omit the number and create a new SPLICE Project. SPLICE does not adopt or map
earlier boards, move their cards or migrate another process's records. Migration from earlier boards or records is
out of SPLICE's scope: you may drive an agent, even inside SPLICE as ordinary project work, to read previous boards
and convert them.

This leaves SPLICE's own upgrade-time lane and record migration intact, as well as inference of
`delivery.statusPrefix` and `issueBindingKey` from your repository's own SPLICE history
([Configuration](../technical-specs/factory/configuration.md#existing-splice-record-keys)). Installing SPLICE does not
perform that upgrade migration.

Private repositories whose GitHub plan lacks rulesets remain supported without a configuration opt-out: step 4.1
reports the limitation without changing settings, and doctor reports `required-check` with `ok: true` and
`warning: true`. Upgrade the plan or make the repository public to enable GitHub enforcement. Until then GitHub does
not enforce the gate, so only SPLICE's queue does.

**Planned docs conversion (approved, not built):** installation will bring all existing loose Markdown under the
configured specs root into the spec system: required frontmatter, placement in the product, technical or overview
tree and registration through the indexes. It will preserve the content; denser cleanup will be proposed as a
separate issue contract. Upgrades will perform the same minimum conversion. See
[Installation and doctor](../product-specs/factory/installation.md#bringing-existing-docs-into-the-spec-system).
The planned, optional `specs.codeRoots` setting will additionally forbid spec links to files under explicitly named
code folders, including Markdown, while leaving link behavior unchanged when unset
([Configuration](../technical-specs/factory/configuration.md#opt-in-code-roots)).

### Adopting a repository with existing CI

Your jobs keep running; they move under SPLICE's scope and gate inside the setup pull request
([Installation and doctor](../product-specs/factory/installation.md#adopting-a-repository-with-existing-ci)). At step
2.2 the installer:

1. **Inventories** the existing workflows and jobs, and keeps their runner as `ci.runsOn`.
2. **Drafts the test plan** (`splice.py plan --propose`: suites, stages and path rules from your workflows).
3. **Wires each job** into `pr-merge.yml` beside SPLICE's `scope`, `specs` and `gate`: it needs `scope`, runs only
   when scope selects its suite, checks out the candidate and is listed in the gate's `needs` (the snippet is in
   [CI](ci.md#adding-a-suite)).
4. **Checks the wiring** with doctor's checks and shows `splice.py plan --explain`: for sample paths, which suites
   run.

Steps 3.1 to 3.4 then check, merge and pull the setup PR before step 4.1 requires the gate.

## 3. Later fixes

Every chat with the SPLICE Factory Assistant starts with a silent `splice.py doctor`; when everything is in place
it says nothing. If a check fails later, the Assistant files an ordinary contract for a Lead to deliver, except a
missing Board, which it repairs itself through the previewed `github-setup project` step on your approval.

## 4. Deliver your first change

1. Ask the Assistant for something small and real. It writes the contract as a GitHub issue.
2. For every proposal, the Assistant first files a Draft issue, then shows the CLI-generated summary card with
   its number and link as plain chat text. Discuss it in chat, never a review form; your decisions are recorded on
   that same issue by a short summary of what you decided, keeping no copy of the reply. Research and decision
   contracts need your approval; other contracts trace to
   something you already accepted, and the Assistant approves them itself. Then give explicit dispatch go.
3. A Delivery Lead opens in its own chat and worktree. It proves every criterion, and its PR goes through the
   single CI lane into `main`.
4. Follow along on the Project board, or by chat name: `Working #N <title>` working, `Input needed #N <title>` waiting on a decision (also planned for delivery holds),
   `Merging #N <title>` in the queue, `Done #N <title>` finished after closure.

From then on every repository change is a contract. Every new chat starts with the same silent `doctor`; when
something broke (a deleted label, an unlinked Project, an edited SPLICE file) it tells you and files the fix. The
full list of checks is in [Installation and doctor](../product-specs/factory/installation.md#doctor).

## What runs on its own

| Machinery | What it does |
|---|---|
| `splice.py` | Every step of a delivery is a command that checks the facts and refuses anything out of order ([Process](process.md)) |
| PR Merge | The `gate / CI gate` required check, one PR at a time ([CI](ci.md)) |
| Preview Release, Check, Manual Promote and Comment Promote | Full runs tag previews; Check reports failures or release-ready previews; you promote by comment or manual fallback |
| Learnings Digest | Daily: gathers what each delivery learned into one issue for the Assistant to triage with you |
| Dependency Dashboard | Daily: lists upgrades, SPLICE included, and files or refreshes Draft ecosystem upgrade contracts, except SPLICE's own upgrades; Dependabot alerts cover security ([Dependency Upkeep](dependencies.md)) |
| Cleanup hook | Removes finished worktrees and branches, after your optional per-issue cleanup command succeeds ([Process](process.md#5-resource-cleanup)) |

## The rules SPLICE keeps

| Rule | What it means for you |
|---|---|
| One SPLICE per repository | The SPLICE your default branch pins. A checkout that is behind refuses (`version-skew`): pull the default branch and start a new chat, so the instructions and the code are the pinned release's. Only an upgrade Lead's worktree is ahead; its commands run the default branch's SPLICE, extracted with `git` ([One SPLICE per repository](../technical-specs/factory/pinned-execution.md)). In CI, the installed reusable workflows run the installed `splice.py`; a pull request that keeps the pin and changes SPLICE's files is refused by CI and, with the default branch's SPLICE, by the queue's merge checks; an upgrade pull request moving the pin is judged by its target release's own checks |
| Upgrades run alone | An upgrade contract (label `splice-upgrade`) dispatches only when no other issue is Working, Input needed or Merging, and nothing else dispatches until it completes ([Delivery lifecycle](../product-specs/factory/lifecycle.md#splice-upgrades-run-alone)) |
| One queue step at a time | Queue steps take a lease on GitHub (`refs/splice/queue-lease`), so Leads on different machines never interleave; a lease left by a dead holder expires ([CI queue](../technical-specs/factory/ci-queue.md#queue-step)) |
| Only trusted accounts count | Delivery records from accounts outside `delivery.trustedAuthors` are ignored, lifecycle commands refuse `untrusted-author` for them, and an outside contributor's pull request is never queued directly: a Lead adopts it on its own branch ([Delivery records](../technical-specs/factory/delivery-records.md#trusted-authors)) |
| Linux, macOS and WSL2 | `splice.py` and `/splice-init` refuse other platforms, and doctor's `platform` check says so |

## How the hosts load SPLICE

SPLICE relies on documented Copilot behavior:

- VS Code (its Copilot and Local harnesses), the Copilot CLI and the Copilot cloud agent load the repository's
  `.github/instructions/*.instructions.md`. `applyTo: "**"` is documented to apply when the agent works with a matching
  file, which is not guaranteed on the first turn before any file is touched (the CLI delivers it "when the agent reads
  or edits a matching file"). So the SPLICE agent and every role skill read
  `.github/instructions/splice.instructions.md` explicitly first.
- Hosts discover project skills and agents only in the repository root's `.github/skills` and `.github/agents` (the CLI
  also walks up from the working directory to the Git root, never down).

Sources: [VS Code custom instructions](https://code.visualstudio.com/docs/agents/reference/custom-instructions-reference),
[Copilot CLI custom instructions](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions),
[VS Code agent skills](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference).

## Teammates

- They need only the repository: SPLICE comes with the checkout. No plugin is needed to work in an installed
  repository; the installer is only for `/splice-init`.
- Add each person's GitHub login to `delivery.trustedAuthors` in `.splice/config.json` (through a contract); until
  then their lifecycle commands refuse `untrusted-author`.
- Each person's first chat with the Assistant writes the cleanup hook in their clone (`doctor` does it).
- After an upgrade merges, each person pulls the default branch and starts a new chat
  ([Installation and doctor](../product-specs/factory/installation.md#teammates-and-version-skew)).

## Upgrading SPLICE

SPLICE is a dependency of your repository. `spliceVersion` in `.splice/config.json` pins the release, and the
Dependency Dashboard lists newer ones next to your other dependencies (a Renovate custom manager reads the pin). You
can also just ask: *"Upgrade SPLICE."* This works even on older pins without `/splice-upgrade`.

In the Factory Assistant, `/splice-upgrade` compares your pin with eligible stable releases and waits
for your choice. `/splice-upgrade 2.3.0` reviews only that target, including a rollback if it is older.
Neither invocation is approval. A repeat shows the existing proposal. The guide needs no installer
plugin and never changes personal preferences. Required migrations are reviewed separately from optional
model and budget tuning; profiles stay off if absent.

1. The Assistant shows the release notes since your version when it can read them, and files the upgrade contract from its fixed template,
   labelled `splice-upgrade`. You approve it and say go; it dispatches once nothing else is in progress.
2. The Lead, in a worktree from the default branch, runs `splice.py upgrade <version>` (a preview), then, on your
   approval of that preview, with `--apply --preview DIGEST`: the digest binds the release, its verified commit and
   the files it writes, so any later change shows a new preview instead. It is the one command that runs another
   release: it fetches the target by its tag, verifies its commit
   and version, and runs the target's `install`, which writes exactly the target's SPLICE files (deleting stale ones),
   its reusable workflows included, the pin and its commit, and any migration the release carries, all previewed.
   Upgrading from a release whose thin workflows called SPLICE remotely also rewrites those calls to the local
   `./.github/workflows/splice-<name>.yml`, keeping your jobs and settings. The Lead's other
   commands keep running the default branch's SPLICE.
   In SPLICE's own repository this also applies to the installed factory under `.github/skills/`, even when its
   version matches `kit/`. Only checks running from source `kit/` code use the source-tree exemption, including
   canary CI checking a sibling checkout of the same source version.
   Release naming migrations also preview the thin workflow renames and canonical reusable calls, preserving
   your jobs and settings. Earlier calls are migrated with the pin, not retained as aliases; new setup files use only promotion
   names ([Installation and doctor](../product-specs/factory/installation.md#release-workflow-naming-migration)).
3. The Lead's proof verifies the upgrade against the target release, fetched again by its tag, so a hand edit
   riding along is refused, and the queue merges only that verified head; the pull request's CI runs the target's
   installed reusable workflows. The queue merges it;
   afterwards every checkout that has not pulled refuses until it does.

The same preview shows missing usage fields required by the verified target on your delivery Project,
with their types and options. Your approval of the exact preview authorizes only those additions.
Existing fields, options and values stay intact, including on rollback. Incompatible or unreadable
fields stop application; changed fields need a fresh preview. Partial failures keep completed additions
and report recovery without duplicating them. The Lead verifies field readback and a clean repeat preview
before proof, so an upgrade does not defer missing usage fields to a later Project repair.

**Integration review:** the upgrade accounts for every affected project configuration,
workflow, code, test and spec reference, with independent correctness and completeness review against the intervening
releases' documented interface mappings. Unavailable notes do not prevent filing, but authorize no unverified
adaptation. The single owning rule is in
[Dependency upkeep](../product-specs/factory/dependency-upkeep.md#splice-upgrade-integration-points).

**Informed approval and handoff:** for a release you name, the validated card comes
with release notes since your pin, highlighting breaking changes, or a notice that the notes are unavailable. A
requested release inside the seven-day dashboard hold shows its age; approval includes early adoption, not a
second waiver. The dashboard hold and its existing exception remain. One explicit reply may approve that issue,
revision and target **and start it when idle**; naming a release or approval alone is not go. If you approve with
specified edits to that offer, the Assistant verifies only those edits, validates and records both decisions on
the amended revision for the same disclosed target, then shows a receipt and starts when idle without another
reply. Other changes, a different target or renewed discussion retain ordinary review and hold rules.
Contract approval is not approval of the installation preview or a human sign-off.

The Assistant lets reserved and active work finish, names blockers and flags one needing you once. It holds new
ordinary starts but preserves full-run repair and urgent-security exceptions while waiting. It rechecks on normal
turns and completion messages without polling, then starts the unchanged upgrade on your original go. The upgrade
itself still runs alone.

At explicit upgrade completion only (`assistant complete-upgrade`, the one command an older checkout runs), a clean
primary checkout on the default branch strictly behind its remote is
fast-forwarded automatically and the outcome reported. Unsafe local work stays untouched with manual recovery
instructions; status and startup doctor do not perform this update. The outgoing Assistant finishes closure and
archives the finished Lead chat when offered, even when checkout recovery is needed. It supplies a short prompt
with the old and new versions and its own chat link. Until the host can select the actual Factory Assistant agent,
you open that agent and paste the prompt; once supported, the outgoing Assistant starts it directly. A general chat
loading a skill is not a substitute. The successor reads available context before archiving the predecessor,
without requiring complete history, and proposes held ordinary work for your fresh go. No hand-written summary or
special startup checklist is needed. See
[Factory Assistant](../product-specs/factory/factory-assistant.md#informed-upgrade-review) and
[One SPLICE per repository](../technical-specs/factory/pinned-execution.md#explicit-upgrade-completion).

For the lane naming upgrade, `install` adds current configuration keys alongside the earlier ones with the same
option ids in the reviewed upgrade PR, so the old engine can still prove, queue and merge it. This is the scoped
exception to preserving non-pin configuration. After merge, the new release's `close` previews the shared-board
and record-comment migration. Only your go applies it, and no issue other than the upgrade's own may be reserved,
Working, Input needed or Merging. Status options are renamed in place, keeping every item's lane and option id.
Existing delivery records, including the upgrade's own, are edited in place, keeping comment identity and all
non-lane fields byte for byte. Closure changes no files; earlier configuration keys remain ignored by the new
engine, never read or translated. Doctor reports them and an ordinary cleanup contract removes them through the
normal queue. Re-runs change nothing already migrated. After closure every reader refuses earlier Project and
record lane names, with no aliases
([Installation and doctor](../product-specs/factory/installation.md#lane-naming-upgrades)).

**Trying a preview release.** Each commit a full run validates on SPLICE's default branch is tagged as a preview
release, `v<version>-preview.<n>`, which the human may later promote into release `v<version>`. To try a preview's
exact code before it is promoted, ask: *"Upgrade SPLICE to v2.3.0-preview.2."* It is the same upgrade contract and
the same steps: the Lead runs `splice.py upgrade 2.3.0-preview.2`, which verifies the tag's commit and that it
declares 2.3.0, and the pin reads `spliceVersion` `2.3.0-preview.2` with that commit. When that preview is promoted,
the upgrade to `2.3.0` moves only `spliceVersion`: the commit and every SPLICE file stay the ones you tried. Only
releases and preview releases install, never a branch, a commit or another tag
([Installation and doctor](../product-specs/factory/installation.md#upgrading-to-a-preview-release)).

Rolling back is another upgrade contract, to the earlier release. Minor and patch releases keep records, statuses and
reusable workflow inputs compatible, with any required file renames previewed and applied by upgrade; a major release reads the open contracts'
records or lists those to re-approve, and its migrations come through `upgrade` in the same pull request
([Installation and doctor](../product-specs/factory/installation.md#release-compatibility)).

**A delivery stuck after merge.** SPLICE 0.35.0 and earlier finalize a merged delivery by fetching its head branch, so
in a repository with GitHub's "Automatically delete head branches" on, a merged issue stays in Merging, phase
`finalizing`, and `lead watch` reports `state-unavailable` (`couldn't find remote ref refs/heads/<N>`) on every retry.
Later releases finalize from `refs/pull/<PR>/head`, which GitHub keeps
([CI queue](../technical-specs/factory/ci-queue.md#queue-merge-2-post-merge-identity)), but the stuck issue blocks the
upgrade (`upgrade-not-idle`). Recover on the affected release, editing no record by hand: recreate the deleted branch at
the PR's recorded head, `git push origin <head SHA>:refs/heads/<head branch>` (`gh pr view <PR> --json
headRefOid,headRefName` reports both), run `splice.py lead --issue N watch` until the issue is Done, then upgrade. SPLICE
neither requires nor changes the auto-delete setting.

**From SPLICE 0.27 or earlier** (the user-level plugin layout), the upgrade migrates the repository, previewed:
`.github/splice/config.json` moves to `.splice/config.json` with the pin and commit, `.github/splice/` goes, the SPLICE
block leaves `.github/copilot-instructions.md` (the file goes only when nothing else remains), `contract.yml` gives way
to `splice-contract.yml`, the plugin recommendation leaves `.github/copilot/settings.json`, and Renovate reads the new
path. Workflows still running `.github/splice/scripts/` are named for replacement in the same pull request. People
then uninstall the old SPLICE plugin; the installer replaces it.

## Uninstalling

Removing SPLICE is a contract too, in this order, so no pull request is ever blocked by a check nothing reports:

1. Remove `gate / CI gate` from the ruleset's required checks.
2. Remove the thin workflows' calls of SPLICE's reusable workflows (and the Renovate rule for SPLICE).
3. Remove the SPLICE-owned files and `.splice/`. Labels and the Project may stay as history.

Each clone's hook goes quiet once the primary checkout has no `splice.py`; delete `.git/hooks/post-checkout`
(restoring `post-checkout.pre-splice` if present) at leisure.

## Publishing SPLICE from a fork

SPLICE releases are tags of the repository that publishes them: `installer/plugin.json`'s `repository` tells
`/splice-init` where to fetch releases, and `kit/.github/skills/splice-cli/version.json`'s `repository` tells an
installed SPLICE where `upgrade` fetches. A fork that publishes its own SPLICE
sets both, releases through promoted previews like SPLICE ([Publishing SPLICE](publishing.md)), and protects its
`v*` tags. Each pin records its release's commit, so a tag moved after a repository installed it is detected.

## Reference

### Commands

Run as `python3 .github/skills/splice-cli/scripts/splice.py <command>` by the Assistant or a Lead; each previews until
`--apply`, on your go for that step. `setup` and `upgrade` apply only the preview you approved, named by the
`--preview DIGEST` its summary prints; a late change to a planned file or value shows a new preview instead, and an
interrupted `setup` rerun with the same digest writes only its remaining steps. `/splice-init` likewise pushes and
merges only the setup branch content its step 2.6 summary showed.

Doctor also reports a remote URL or configuration value embedding a credential (by name, never the credential) and
whether commits are authored with a GitHub no-reply address, changing no Git configuration. Its privacy guidance
labels each safeguard as an engine control (the publication check every publisher applies, private local state,
approved previews, these doctor checks), a human review (what authors read before writing public text, the author
address and remote URLs you set) or a platform limit (GitHub's edit history, notifications already sent and the
addresses in pushed commits).

| Step | Command |
|---|---|
| Readiness | `doctor` (writes only this clone's hook; its last line lists what finalizing setup completes) |
| Seeded files | `setup` |
| Upgrade or rollback | `upgrade <version>` |
| Labels | `github-setup labels` |
| Project | `github-setup project` (`--number N` reuses a Project, `--new` forces one) |
| Ruleset | `github-setup ruleset` (warns without blocking setup when the plan does not support rulesets on a private repository; only SPLICE's queue then enforces the gate) |
| Alerts | `github-setup alerts` |

`install` is run only as a fetched release, by `/splice-init` and `upgrade`. Every option and refusal is in
[Command line](../technical-specs/factory/command-line.md#tool-commands); every `doctor` check is in
[Installation and doctor](../product-specs/factory/installation.md#doctor). The SPLICE Factory Assistant uses the
native session tools (`create_session`, `send_message`, `list_sessions`, `get_session_context`, `archive_chat`);
Leads use `rename_chat`.

### Repository layout after setup

```text
.splice/config.json                   # yours: the pin (spliceVersion, spliceCommit), default branch, labels,
                                      # trusted authors, Project, specs, research, CI suites, profiles
.github/
  skills/splice-*/                    # SPLICE-owned: the skills; splice-cli/scripts/ holds all SPLICE code
  agents/splice-factory-assistant.agent.md
  instructions/splice.instructions.md
  ISSUE_TEMPLATE/splice-contract.yml
  workflows/splice-*.yml              # SPLICE-owned: the reusable workflows the thin workflows below call
  workflows/pr-merge.yml              # PR fast gate: SPLICE's scope -> your suite jobs + SPLICE's spec check -> gate
  workflows/preview-release.yml       # full runs on the default branch; tags previews
  workflows/preview-release-check.yml # files the failure contract
  workflows/preview-release-manual-promote.yml # releases a qualifying preview
  workflows/learnings-digest.yml      # daily digest of closure learnings
  workflows/dependency-dashboard.yml  # daily dashboard; files Draft ecosystem upgrades, SPLICE's own upgrades separate
  renovate.json                       # dashboard settings; tracks the SPLICE pin
  pull_request_template.md
docs/README.md, docs/product-specs/README.md, docs/technical-specs/README.md
                                      # seeded when absent: the spec indexes (see Specs)
research/README.md                    # seeded when absent: the research folder rules
```

SPLICE's reusable workflows are installed in your repository, so your GitHub Actions never need to read SPLICE's
repository. The configuration keys are in [Configuration](../technical-specs/factory/configuration.md).
